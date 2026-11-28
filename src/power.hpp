#pragma once
#include "system.hpp"

namespace osense {

inline bool offers(const std::string &choices, const std::string &option) {
  std::istringstream list(choices);
  for (std::string item; list >> item;)
    if (item == option) return true;
  return false;
}

using PowerSettings = std::vector<std::pair<fs::path, std::string>>;

// Confirma as escritas e tenta restaurar os atributos já tocados se alguma falhar.
inline void applyPowerSettings(const PowerSettings &settings, const WriteFn &write) {
  PowerSettings previous;
  for (const auto &[path, next] : settings) {
    auto current = value(path);
    if (current.empty()) throw std::runtime_error("Interface de energia indisponível.");
    previous.emplace_back(path, current);
  }
  for (size_t i = 0; i < settings.size(); ++i) {
    const auto &[path, next] = settings[i];
    if (value(path) == next) continue;
    try {
      write(path, next);
      if (value(path) != next) throw std::runtime_error("O driver não confirmou o valor.");
    } catch (const std::exception &e) {
      for (size_t j = i + 1; j > 0; --j) {
        const auto &[changed, before] = previous[j - 1];
        if (value(changed) != before) {
          try { write(changed, before); } catch (...) {}
        }
      }
      const bool restored = std::all_of(previous.begin(), previous.begin() + i + 1,
          [](const auto &saved) { return value(saved.first) == saved.second; });
      throw std::runtime_error(path.filename().string() + ": " + e.what() +
                               (restored ? " Estado anterior restaurado."
                                         : " Restauração não confirmada."));
    }
  }
}

inline PowerSettings cpuPowerSettings(const std::string &mode,
                                      const fs::path &root = "/sys") {
  PowerSettings settings;
  for (const auto &policy : numberedDirs(root / "devices/system/cpu/cpufreq", "policy")) {
    const auto governor = policy / "scaling_governor";
    if (!pathExists(governor)) continue;
    auto governors = value(policy / "scaling_available_governors");
    const auto epp = policy / "energy_performance_preference";
    auto preferences = value(policy / "energy_performance_available_preferences");
    const std::string preference = mode == "eco" ? "power" : "balance_performance";
    // intel_pstate em modo ativo usa powersave para EPP dinâmico.
    if (mode != "performance" && pathExists(epp) && offers(preferences, preference) &&
        offers(governors, "powersave")) {
      settings.emplace_back(governor, "powersave");
      settings.emplace_back(epp, preference);
      continue;
    }
    const auto choices = mode == "eco" ? std::vector<std::string>{"powersave"} :
                         mode == "auto" ? std::vector<std::string>{"schedutil", "ondemand", "conservative"} :
                                          std::vector<std::string>{"performance"};
    auto candidate = std::find_if(choices.begin(), choices.end(),
                                  [&](const auto &name) { return offers(governors, name); });
    if (candidate == choices.end()) return {};
    settings.emplace_back(governor, *candidate);
  }
  return settings;
}

// Seleciona uma NVIDIA secundária em um sistema híbrido Acer.
inline fs::path runtimeGpu(const fs::path &root = "/sys") {
  if (!isAcer(root)) return {};
  fs::path gpu;
  bool bootGraphics = false;
  for (const auto &device : children(root / "bus/pci/devices")) {
    const auto kind = value(device / "class");
    if (kind != "0x030000" && kind != "0x030200") continue;
    const auto vendor = value(device / "vendor");
    const auto boot = value(device / "boot_vga");
    if (boot == "1" && (vendor == "0x8086" || vendor == "0x1002"))
      bootGraphics = true;
    if (vendor == "0x10de" && boot == "0" && pathExists(device / "driver") &&
        pathExists(device / "power/control") && pathExists(device / "power/runtime_status")) {
      if (!gpu.empty()) return {};
      gpu = device;
    }
  }
  return bootGraphics ? gpu : fs::path{};
}

inline PowerSettings gpuPowerSettings(const fs::path &gpu, const std::string &mode) {
  if (gpu.empty() || (mode != "auto" && mode != "on")) return {};
  PowerSettings settings{{gpu / "power/control", mode}};
  if (mode == "auto") {
    const auto address = gpu.filename().string();
    const auto slot = address.substr(0, address.rfind('.'));
    for (const auto &device : children(gpu.parent_path())) {
      if (device == gpu || device.filename().string().rfind(slot + ".", 0) != 0 ||
          value(device / "vendor") != "0x10de") continue;
      const auto kind = value(device / "class");
      if (kind != "0x040300" && kind != "0x0c0330" && kind != "0x0c8000") continue;
      if (pathExists(device / "power/control"))
        settings.emplace_back(device / "power/control", "auto");
    }
  }
  return settings;
}
} // namespace osense
