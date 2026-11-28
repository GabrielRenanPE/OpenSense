#pragma once
#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <system_error>
#include <tuple>
#include <utility>
#include <vector>
namespace osense {
namespace fs = std::filesystem;
inline std::string read(const fs::path &p) {
  std::ifstream f(p);
  std::string s;
  std::getline(f, s);
  return s;
}
inline std::optional<double> number(const std::string &s) {
  try {
    size_t n;
    double d = std::stod(s, &n);
    if (n == s.size() && std::isfinite(d))
      return d;
  } catch (...) {
  }
  return {};
}
// Converte para int somente se o valor estiver dentro de [lo, hi]. Valores
// lidos do sysfs vêm de drivers; um double fora do alcance de int tem
// comportamento indefinido ao ser convertido, então nunca convertemos às cegas.
inline std::optional<int> boundedInt(const std::optional<double> &v, int lo,
                                     int hi) {
  if (v && *v >= lo && *v <= hi)
    return int(*v);
  return std::nullopt;
}
inline std::vector<fs::path> children(const fs::path &p) {
  std::vector<fs::path> v;
  std::error_code e;
  for (fs::directory_iterator i(p, e), end; i != end && !e; i.increment(e))
    v.push_back(i->path());
  std::sort(v.begin(), v.end());
  return v;
}
inline bool exists(const fs::path &p) {
  std::error_code e;
  return fs::exists(p, e);
}
inline fs::path sense(const std::string &name, const fs::path &sys = "/sys") {
  for (auto group : {"nitro_sense", "predator_sense"}) {
    auto p = sys / "module/linuwu_sense/drivers/platform:acer-wmi/acer-wmi" /
             group / name;
    if (osense::exists(p))
      return p;
  }
  return {};
}
inline std::vector<fs::path> batteries(const fs::path &sys = "/sys") {
  std::vector<fs::path> v;
  for (auto p : children(sys / "class/power_supply"))
    if (read(p / "type") == "Battery" && read(p / "scope") != "Device" &&
        read(p / "present") != "0")
      v.push_back(p);
  return v;
}
struct Health {
  double full, design, percent;
  std::string unit;
};
inline std::optional<Health> health(const fs::path &p) {
  for (auto prefix : {"energy", "charge"}) {
    auto f = number(read(p / (std::string(prefix) + "_full"))),
         d = number(read(p / (std::string(prefix) + "_full_design")));
    if (f && d && *f > 0 && *d > 0)
      return Health{*f / 1e6, *d / 1e6, 100 * *f / *d,
                    std::string(prefix) == "energy" ? "Wh" : "Ah"};
  }
  return {};
}
struct Control {
  fs::path path;
  bool standard = false;
};
inline Control protection(const fs::path &sys = "/sys") {
  auto b = batteries(sys);
  if (b.size() != 1)
    return {};
  auto p = b[0] / "charge_control_end_threshold";
  if (osense::exists(p))
    return {p, true};
  auto vendor = read(sys / "class/dmi/id/sys_vendor");
  std::transform(vendor.begin(), vendor.end(), vendor.begin(), ::tolower);
  if (vendor.find("acer") != std::string::npos) {
    auto healthMode = sys / "bus/wmi/drivers/acer-wmi-battery/health_mode";
    if (osense::exists(healthMode))
      return {healthMode, false};
    return {sense("battery_limiter", sys), false};
  }
  return {};
}
// ---------------------------------------------------------------- 0.3.x
// Tudo acima é o núcleo original, sem alterações. O que vem abaixo é novo:
// ventoinhas, modo manual e perfil térmico. Estes helpers não mudam o
// comportamento de read()/number() usados pelo código antigo.
inline constexpr int kFanMin = 25;  // limite inferior do modo manual (%)
inline constexpr int kFanMax = 100; // limite superior do modo manual (%)
// Valores de pwmN_enable da interface hwmon padrão do kernel.
inline constexpr const char *kPwmManual = "1";
inline constexpr const char *kPwmAuto = "2";

inline std::string trim(std::string s) {
  auto space = [](unsigned char c) { return std::isspace(c) != 0; };
  while (!s.empty() && space(s.back()))
    s.pop_back();
  size_t i = 0;
  while (i < s.size() && space(s.at(i)))
    ++i;
  return s.substr(i);
}
inline std::string lower(std::string s) {
  std::transform(s.begin(), s.end(), s.begin(),
                 [](unsigned char c) { return char(std::tolower(c)); });
  return s;
}
// Primeira linha do arquivo, sem espaços nas pontas (usado só pelo código novo).
inline std::string value(const fs::path &p) { return trim(read(p)); }
inline bool pathExists(const fs::path &p) { return osense::exists(p); }
inline bool isAcer(const fs::path &sys = "/sys") {
  return lower(read(sys / "class/dmi/id/sys_vendor")).find("acer") !=
         std::string::npos;
}
// Diretórios filhos de `dir` cujo nome é <prefix><número>, em ordem numérica.
inline std::vector<fs::path> numberedDirs(const fs::path &dir,
                                          const std::string &prefix) {
  std::vector<std::pair<int, fs::path>> found;
  for (auto &p : children(dir)) {
    auto name = p.filename().string();
    if (name.rfind(prefix, 0) != 0 || name.size() == prefix.size() ||
        name.size() > prefix.size() + 6)
      continue;
    auto digits = name.substr(prefix.size());
    if (std::all_of(digits.begin(), digits.end(),
                    [](unsigned char c) { return std::isdigit(c) != 0; }))
      found.emplace_back(std::stoi(digits), p);
  }
  std::sort(found.begin(), found.end());
  std::vector<fs::path> out;
  for (auto &f : found)
    out.push_back(f.second);
  return out;
}

struct Sensor {
  std::string chip, label, unit;
  std::optional<double> value;
};
inline std::vector<Sensor> sensors(const fs::path &sys = "/sys",
                                   bool includeNvidia = true) {
  std::vector<Sensor> result;
  for (auto chip : children(sys / "class/hwmon")) {
    auto name = read(chip / "name");
    if (!includeNvidia && (name == "nouveau" || name == "nvidia" ||
                           value(chip / "device/vendor") == "0x10de"))
      continue;
    for (auto p : children(chip)) {
      auto n = p.filename().string();
      bool temp = n.rfind("temp", 0) == 0, fan = n.rfind("fan", 0) == 0;
      if (!(temp || fan) || n.size() < 7 || n.substr(n.size() - 6) != "_input")
        continue;
      auto base = n.substr(0, n.size() - 6);
      auto label = read(chip / (base + "_label"));
      auto v = number(read(p));
      if (read(chip / (base + "_fault")) == "1")
        v = {};
      if (v && temp)
        *v /= 1000;
      result.push_back(
          {name, label.empty() ? base : label, temp ? "°C" : "RPM", v});
    }
  }
  return result;
}

// Maior temperatura entre os sensores de CPU conhecidos.
inline std::optional<double> cpuTemperature(const std::vector<Sensor> &all) {
  std::optional<double> best;
  for (auto &s : all)
    if (s.unit == "°C" && s.value &&
        (s.chip == "coretemp" || s.chip == "k10temp" || s.chip == "zenpower"))
      best = best ? std::max(*best, *s.value) : *s.value;
  return best;
}

// --------------------------------------------------------------- ventoinhas
// Prioridade: PWM do acer-wmi (hwmon "acer"); depois fan_speed do Linuwu-Sense.
enum class FanKind { None, HwmonPwm, Linuwu };
struct FanBackend {
  FanKind kind = FanKind::None;
  std::vector<fs::path> pwm, enable; // pares pwmN / pwmN_enable
  fs::path speed;                    // Linuwu: fan_speed ("cpu,gpu" em %)
  bool available() const { return kind != FanKind::None; }
};
inline FanBackend fanBackend(const fs::path &root = "/sys") {
  FanBackend fb;
  for (auto dir : numberedDirs(root / "class/hwmon", "hwmon")) {
    if (value(dir / "name") != "acer")
      continue;
    for (int n = 1; n <= 4; ++n) {
      auto pwm = dir / ("pwm" + std::to_string(n));
      auto enable = dir / ("pwm" + std::to_string(n) + "_enable");
      if (pathExists(pwm) && pathExists(enable)) {
        fb.pwm.push_back(pwm);
        fb.enable.push_back(enable);
      }
    }
    if (!fb.pwm.empty()) {
      fb.kind = FanKind::HwmonPwm;
      return fb;
    }
  }
  auto speed = isAcer(root) ? sense("fan_speed", root) : fs::path{};
  if (!speed.empty()) {
    fb.kind = FanKind::Linuwu;
    fb.speed = speed;
  }
  return fb;
}
inline int pwmFromPercent(int percent) { return (percent * 255 + 50) / 100; }
inline int percentFromPwm(int pwm) { return (pwm * 100 + 127) / 255; }

struct FanChannel {
  std::string mode;
  std::optional<int> pwm;
};
struct FanState {
  bool known = false;
  bool automatic = false;
  bool divergent = false;
  int percent = -1; // only when every channel agrees
  std::vector<FanChannel> channels;
};
inline std::vector<int> linuwuValues(const std::string &text) {
  auto comma = text.find(',');
  if (comma == std::string::npos || text.find(',', comma + 1) != std::string::npos) return {};
  auto a = number(text.substr(0, comma)), b = number(text.substr(comma + 1));
  if (!a || !b || *a != std::floor(*a) || *b != std::floor(*b)) return {};
  auto x = boundedInt(a, 0, 100), y = boundedInt(b, 0, 100);
  return x && y ? std::vector<int>{*x, *y} : std::vector<int>{};
}
inline FanState fanState(const FanBackend &fb) {
  FanState st;
  if (fb.kind == FanKind::HwmonPwm && !fb.enable.empty() && fb.enable.size() == fb.pwm.size()) {
    bool allAuto = true, allManual = true;
    for (size_t i = 0; i < fb.enable.size(); ++i) {
      auto mode = value(fb.enable[i]);
      st.channels.push_back({mode, boundedInt(number(value(fb.pwm[i])), 0, 255)});
      allAuto = allAuto && mode == kPwmAuto;
      allManual = allManual && mode == kPwmManual;
    }
    st.known = allAuto || allManual;
    st.automatic = allAuto;
    if (allManual) {
      const auto first = st.channels[0].pwm;
      bool equal = first.has_value();
      for (const auto &c : st.channels) equal = equal && c.pwm && c.pwm == first;
      if (equal) st.percent = percentFromPwm(*first);
      else st.divergent = true;
    } else if (!allAuto) st.divergent = true;
  } else if (fb.kind == FanKind::Linuwu) {
    auto text = value(fb.speed);
    auto values = linuwuValues(text);
    if (values.size() == 2) {
      st.known = true;
      st.automatic = values[0] == 0 && values[1] == 0;
      st.divergent = values[0] != values[1];
      for (int pct : values) st.channels.push_back({pct == 0 ? "2" : "1", pwmFromPercent(pct)});
      if (!st.automatic && !st.divergent) st.percent = values[0];
    } else if (text.find(',') != std::string::npos) {
      st.divergent = true; // invalid data must never become a plausible percentage
    }
  }
  return st;
}
inline std::string fanChannelSummary(const FanState &state) {
  std::string out;
  for (size_t i = 0; i < state.channels.size(); ++i) {
    const auto &c = state.channels[i];
    if (!out.empty()) out += " · ";
    out += "Canal " + std::to_string(i + 1) + ": ";
    if (c.mode == "2") out += "Automático";
    else if (c.mode == "0") out += "Máximo (firmware)";
    else if (c.mode == "1") out += c.pwm ? "Manual " + std::to_string(percentFromPwm(*c.pwm)) + "%" : "Manual, leitura inválida";
    else out += "estado desconhecido";
  }
  return out.empty() ? "Sem confirmação dos canais" : out;
}

// "fan-manual:60" → 60, somente inteiros de 25 a 100 sem sinal nem espaços.
inline std::optional<int> manualPercent(const std::string &cmd) {
  const std::string prefix = "fan-manual:";
  if (cmd.rfind(prefix, 0) != 0)
    return std::nullopt;
  auto digits = cmd.substr(prefix.size());
  if (digits.empty() || digits.size() > 3 ||
      !std::all_of(digits.begin(), digits.end(),
                   [](unsigned char c) { return std::isdigit(c) != 0; }))
    return std::nullopt;
  int value = std::stoi(digits);
  if (value < kFanMin || value > kFanMax)
    return std::nullopt;
  return value;
}
// Proteção conservadora do modo manual; não substitui a proteção do firmware.
inline bool manualSpeedSafe(int percent, std::optional<double> cpuTemp) {
  if (percent < kFanMin || percent > kFanMax)
    return false;
  if (!cpuTemp)
    return percent >= 40;
  if (*cpuTemp >= 85)
    return percent >= 70;
  if (*cpuTemp >= 70)
    return percent >= 40;
  return true;
}


// Writes are injectable for isolated failure tests. Recovery is confirmed by
// readback per channel; a failed Auto request is never rolled back to Manual.
using WriteFn = std::function<void(const fs::path &, const std::string &)>;
inline bool restoreHwmonAuto(const FanBackend &fb, const WriteFn &write) {
  for (const auto &e : fb.enable) {
    try { write(e, kPwmAuto); } catch (...) {} // continue with the other channels
  }
  return !fb.enable.empty() && std::all_of(fb.enable.begin(), fb.enable.end(),
      [](const fs::path &e) { return value(e) == kPwmAuto; });
}
inline void applyHwmonFan(const FanBackend &fb, const std::string &cmd,
                          const WriteFn &write) {
  if (fb.enable.empty() || fb.enable.size() != fb.pwm.size())
    throw std::runtime_error("Interface PWM incompleta. Nenhuma alteração enviada.");
  if (cmd == "fan-auto") {
    if (!restoreHwmonAuto(fb, write))
      throw std::runtime_error("Retorno ao Automático não confirmado em todos os canais. " + fanChannelSummary(fanState(fb)));
    return;
  }
  int percent = cmd == "fan-max" ? kFanMax : manualPercent(cmd).value_or(-1);
  if (percent < kFanMin || percent > kFanMax)
    throw std::runtime_error("Comando de ventoinha inválido.");
  const auto before = fanState(fb);
  bool restorable = before.channels.size() == fb.enable.size();
  for (const auto &c : before.channels)
    restorable = restorable && (c.mode == "2" || c.mode == "0" || (c.mode == "1" && c.pwm));
  if (!restorable)
    throw std::runtime_error("Estado anterior inválido. Use Retornar ao Automático antes do Manual.");
  const int target = pwmFromPercent(percent);
  try {
    for (const auto &e : fb.enable) write(e, kPwmManual);
    for (const auto &p : fb.pwm) write(p, std::to_string(target));
    for (size_t i = 0; i < fb.pwm.size(); ++i) {
      auto now = boundedInt(number(value(fb.pwm[i])), 0, 255);
      if (value(fb.enable[i]) != kPwmManual || !now || std::abs(*now - target) > 3)
        throw std::runtime_error("O driver não confirmou a velocidade solicitada.");
    }
  } catch (const std::exception &error) {
    // Restore the previous manual values, not just pwmN_enable. In Auto the
    // PWM is firmware-controlled and must not be restored as a manual setpoint.
    for (size_t i = 0; i < fb.enable.size(); ++i) {
      const auto &c = before.channels[i];
      try {
        if (c.mode == "1" && value(fb.pwm[i]) != std::to_string(*c.pwm))
          write(fb.pwm[i], std::to_string(*c.pwm));
        write(fb.enable[i], c.mode);
      } catch (...) {} // confirmed below; never claim an unverified rollback
    }
    bool restored = true;
    for (size_t i = 0; i < fb.enable.size(); ++i) {
      const auto &c = before.channels[i];
      restored = restored && value(fb.enable[i]) == c.mode;
      if (c.mode == "1") restored = restored && boundedInt(number(value(fb.pwm[i])), 0, 255) == c.pwm;
    }
    std::string result;
    if (restored) result = "Estado anterior restaurado e confirmado por canal.";
    else if (restoreHwmonAuto(fb, write)) result = "Restauração anterior falhou; Automático confirmado em todos os canais.";
    else result = "RECUPERAÇÃO NÃO CONFIRMADA. Confira as RPM e tente Retornar ao Automático.";
    throw std::runtime_error(std::string(error.what()) + " " + result + " " + fanChannelSummary(fanState(fb)));
  }
}
inline std::string commandValue(const std::string &cmd, bool standard);
inline void applyLinuwuFan(const FanBackend &fb, const std::string &cmd, const WriteFn &write) {
  const auto target = commandValue(cmd, false);
  if (target.empty() || cmd.rfind("fan-", 0) != 0) throw std::runtime_error("Comando de ventoinha inválido.");
  const auto before = value(fb.speed);
  try {
    write(fb.speed, target);
    if (value(fb.speed) != target) throw std::runtime_error("Linuwu não confirmou a velocidade solicitada.");
  } catch (const std::exception &error) {
    bool restored = false;
    if (cmd != "fan-auto" && linuwuValues(before).size() == 2) {
      try { write(fb.speed, before); restored = value(fb.speed) == before; } catch (...) {}
    }
    bool automatic = false;
    if (!restored) {
      try { write(fb.speed, "0,0"); } catch (...) {}
      automatic = value(fb.speed) == "0,0";
    }
    throw std::runtime_error(std::string(error.what()) + (restored ? " Estado anterior restaurado." : automatic ? " Automático confirmado." : " RECUPERAÇÃO NÃO CONFIRMADA."));
  }
}

// ------------------------------------------------------- perfil de plataforma
struct PlatformProfile {
  bool present = false;
  std::string driver, choices;
};
inline PlatformProfile platformProfile(const fs::path &root = "/sys") {
  PlatformProfile info;
  for (auto dir : numberedDirs(root / "class/platform-profile",
                               "platform-profile-")) {
    info.present = true;
    info.driver = value(dir / "name");
    info.choices = value(dir / "choices");
    return info;
  }
  if (pathExists(root / "firmware/acpi/platform_profile")) {
    info.present = true;
    info.driver = "acpi";
    info.choices = value(root / "firmware/acpi/platform_profile_choices");
  }
  return info;
}


// Perfil térmico gravável: somente o dispositivo "acer-wmi" do platform_profile.
struct ProfileTarget {
  fs::path profile;
  std::string choices;
};
inline std::optional<ProfileTarget> acerProfile(const fs::path &root = "/sys") {
  for (auto dir :
       numberedDirs(root / "class/platform-profile", "platform-profile-")) {
    auto profile = dir / "profile";
    if (value(dir / "name") == "acer-wmi" && pathExists(profile))
      return ProfileTarget{profile, value(dir / "choices")};
  }
  return std::nullopt;
}
// Perfis candidatos por modo, do preferido ao alternativo. O firmware do
// ANV15-51 recusa "performance"; então "balanced-performance" é o mais alto.
inline std::vector<std::string> profileCandidates(const std::string &mode) {
  if (mode == "eco")
    return {"low-power", "quiet"};
  if (mode == "auto")
    return {"balanced"};
  if (mode == "performance")
    return {"performance", "balanced-performance"};
  return {};
}
inline std::string modeFromProfile(const std::string &value) {
  if (value == "low-power" || value == "quiet")
    return "eco";
  if (value == "balanced")
    return "auto";
  if (value == "balanced-performance" || value == "performance")
    return "performance";
  return {};
}
// Aplica o primeiro candidato aceito pelo firmware e confirmado por leitura.
// Devolve o perfil aplicado; se nenhum servir, restaura o anterior e lança.
inline std::string applyPlatformProfile(const ProfileTarget &target,
                                        const std::string &mode,
                                        const WriteFn &write) {
  std::istringstream tokens(target.choices);
  std::vector<std::string> offered;
  for (std::string t; tokens >> t;)
    offered.push_back(t);
  auto previous = value(target.profile);
  std::string tried;
  for (auto &candidate : profileCandidates(mode)) {
    if (std::find(offered.begin(), offered.end(), candidate) == offered.end())
      continue;
    tried += (tried.empty() ? "" : ", ") + candidate;
    try {
      write(target.profile, candidate);
    } catch (...) {
      continue;
    }
    if (value(target.profile) == candidate)
      return candidate;
  }
  if (!previous.empty() && value(target.profile) != previous)
    try {
      write(target.profile, previous);
    } catch (...) {
    }
  throw std::runtime_error(
      tried.empty()
          ? "O firmware não oferece nenhum perfil compatível com este modo."
          : "O firmware recusou os perfis tentados (" + tried +
                "). Nenhuma alteração confirmada.");
}

// ----------------------------------------------------------- ações do auxiliar
inline bool allowed(const std::string &cmd) {
  for (const auto &prefix : {std::string("gpu-hybrid:"), std::string("gpu-integrated:")})
    if (cmd.rfind(prefix, 0) == 0) {
      const auto token = cmd.substr(prefix.size());
      return token.size() == 64 && std::all_of(token.begin(), token.end(), [](char c) {
        return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'); });
    }
  for (auto fixed : {"gpu-plan-hybrid", "gpu-plan-integrated", "battery-on",
                     "battery-off", "fan-auto", "fan-max", "profile-eco",
                     "profile-auto", "profile-performance",
                     "governor-performance", "governor-powersave", "governor-balanced"})
    if (cmd == fixed)
      return true;
  return manualPercent(cmd).has_value();
}
inline bool livePowerOperation(const std::string &cmd) {
  return cmd == "battery-on" || cmd == "battery-off" ||
         cmd == "gpu-runtime-auto" || cmd == "gpu-runtime-on";
}
inline std::string commandValue(const std::string &cmd, bool standard) {
  if (cmd == "battery-on")
    return standard ? "80" : "1";
  if (cmd == "battery-off")
    return standard ? "100" : "0";
  if (cmd == "fan-auto")
    return "0,0";
  if (cmd == "fan-max")
    return "100,100";
  if (auto p = manualPercent(cmd))
    return std::to_string(*p) + "," + std::to_string(*p);
  return {};
}
inline bool pwmAttribute(const std::string &name) {
  if (name.size() < 4 || name.rfind("pwm", 0) != 0 || name[3] < '1' ||
      name[3] > '4')
    return false;
  return name.size() == 4 || name.substr(4) == "_enable";
}
// Driver-wide health_mode stays under /sys/bus; allow only this exact
// attribute. (0.3.x: além disso, só atributos conhecidos em /sys/devices.)
// `path` deve ser o caminho canônico.
inline bool permittedTarget(const fs::path &path, bool battery) {
  auto s = path.generic_string();
  auto name = path.filename().string();
  if (battery) {
    if (s == "/sys/bus/wmi/drivers/acer-wmi-battery/health_mode")
      return true;
    return s.rfind("/sys/devices/", 0) == 0 &&
           (name == "charge_control_end_threshold" || name == "battery_limiter");
  }
  if (s.rfind("/sys/devices/", 0) != 0)
    return false;
  if (name == "fan_speed")
    return true;
  if (name == "profile")
    return path.parent_path().filename().string().rfind("platform-profile-", 0) ==
               0 &&
           value(path.parent_path() / "name") == "acer-wmi";
  return pwmAttribute(name) && value(path.parent_path() / "name") == "acer";
}
} // namespace osense
