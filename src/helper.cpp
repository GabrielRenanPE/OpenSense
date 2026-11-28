#include "power.hpp"
#include <fcntl.h>
#include <iostream>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
using namespace osense;

static void writeSysfs(const fs::path &path, const std::string &value) {
  std::ofstream f(path);
  if (!f)
    throw std::runtime_error("Driver não permitiu a escrita.");
  f << value << '\n';
  f.flush();
  if (!f)
    throw std::runtime_error("Driver recusou a alteração.");
}

// Grava em um atributo permitido; o caminho canônico é revalidado a cada vez.
static void writeAttribute(const fs::path &target, const std::string &value,
                           bool battery) {
  auto path = fs::canonical(target);
  if (!permittedTarget(path, battery))
    throw std::runtime_error("Interface de hardware inesperada.");
  writeSysfs(path, value);
}

int main(int argc, char **argv) {
#ifdef OPENSENSE_POWER_ONLY
  if (argc != 2 || !livePowerOperation(argv[1])) {
    std::cerr << "Operação fora do controle de energia em tempo real.\n";
    return 2;
  }
#else
  if (argc != 2 || !allowed(argv[1])) {
    std::cerr << "Operação não permitida.\n";
    return 2;
  }
#ifdef OPENSENSE_FAN_ONLY
  // This binary has a separate Polkit action. Never permit GPU/battery here.
  const std::string operation = argv[1];
  if (!(operation.rfind("fan-", 0) == 0 ||
        operation.rfind("profile-", 0) == 0 ||
        operation.rfind("governor-", 0) == 0)) {
    std::cerr << "Operação fora do controle de resfriamento.\n";
    return 2;
  }
#endif
#endif
  if (geteuid() != 0) {
    std::cerr << "Autenticação administrativa necessária.\n";
    return 2;
  }
  int lock = open("/run/opensense.lock", O_CREAT | O_RDWR | O_NOFOLLOW, 0600);
  if (lock < 0 || flock(lock, LOCK_EX | LOCK_NB)) {
    std::cerr << "Outra alteração está em andamento.\n";
    return 2;
  }
  std::string cmd = argv[1];
  try {
#if !defined(OPENSENSE_FAN_ONLY) && !defined(OPENSENSE_POWER_ONLY)
    if (cmd.rfind("gpu-", 0) == 0) {
      struct stat st{};
      const char *script = OPENSENSE_MAINTENANCE_PATH;
      if (lstat(script, &st) || st.st_uid != 0 || (st.st_mode & 0022) || !S_ISREG(st.st_mode))
        throw std::runtime_error("Auxiliar de manutenção ausente ou não confiável. Reinstale o aplicativo.");
      std::error_code error;
      auto real = fs::canonical(script, error);
      if (error) throw std::runtime_error("Caminho de manutenção inválido.");
      for (auto parent = real.parent_path(); !parent.empty(); parent = parent.parent_path()) {
        if (stat(parent.c_str(), &st) || st.st_uid != 0 || (st.st_mode & 0022))
          throw std::runtime_error("Diretório do auxiliar sem permissões confiáveis.");
        if (parent == parent.root_path()) break;
      }
      const bool plan = cmd.rfind("gpu-plan-", 0) == 0;
      const auto mode = plan ? cmd.substr(9) : cmd.substr(4, cmd.find(':') - 4);
      const auto token = plan ? std::string() : cmd.substr(cmd.find(':') + 1);
      char python[] = "/usr/bin/python3", isolated[] = "-I";
      char planArg[] = "gpu-plan", applyArg[] = "gpu-apply", planFlag[] = "--plan";
      char *args[] = {python, isolated, const_cast<char *>(script), plan ? planArg : applyArg,
        const_cast<char *>(mode.c_str()), plan ? nullptr : planFlag,
        plan ? nullptr : const_cast<char *>(token.c_str()), nullptr};
      char path[] = "PATH=/usr/sbin:/usr/bin:/sbin:/bin", home[] = "HOME=/root", lang[] = "LC_ALL=C";
      char *env[] = {path, home, lang, nullptr};
      execve(python, args, env);
      throw std::runtime_error("Não foi possível iniciar a manutenção gráfica validada.");
    }
#endif
#ifdef OPENSENSE_POWER_ONLY
    if (cmd == "gpu-runtime-auto" || cmd == "gpu-runtime-on") {
      auto settings = gpuPowerSettings(runtimeGpu(), cmd.substr(12));
      if (settings.empty()) throw std::runtime_error("NVIDIA secundária compatível não encontrada.");
      applyPowerSettings(settings, [](const fs::path &attribute, const std::string &next) {
        auto device = fs::canonical(attribute.parent_path().parent_path());
        auto path = fs::canonical(attribute);
        if (device.string().rfind("/sys/devices/pci", 0) != 0 ||
            path != device / "power/control" || value(device / "vendor") != "0x10de" ||
            (next != "auto" && next != "on"))
          throw std::runtime_error("Interface de energia PCI inesperada.");
        writeSysfs(path, next);
      });
      std::cout << (cmd == "gpu-runtime-auto" ? "Suspensão da NVIDIA permitida quando ociosa.\n"
                                               : "Política NVIDIA sempre disponível confirmada.\n");
      return 0;
    }
#else
    if (cmd.rfind("profile-", 0) == 0) {
      if (!isAcer())
        throw std::runtime_error(
            "Perfil térmico requer interface Acer compatível.");
      auto target = acerProfile();
      if (!target)
        throw std::runtime_error("Perfil de plataforma do acer-wmi não "
                                 "disponível. Nenhuma alteração realizada.");
      auto applied = applyPlatformProfile(
          *target, cmd.substr(8), [](const fs::path &p, const std::string &v) {
            writeAttribute(p, v, false);
          });
      std::cout << "Perfil térmico confirmado pelo firmware: " << applied
                << ".\n";
      return 0;
    }
    if (cmd.rfind("fan-", 0) == 0) {
      if (!isAcer())
        throw std::runtime_error(
            "Controle de ventoinha requer interface Acer compatível.");
      auto fb = fanBackend();
      if (!fb.available())
        throw std::runtime_error("Controle não disponibilizado pelo driver. "
                                 "Nenhuma alteração realizada.");
      if (auto percent = manualPercent(cmd))
        if (!manualSpeedSafe(*percent, cpuTemperature(sensors())))
          throw std::runtime_error(
              "Velocidade recusada por segurança: com a temperatura atual (ou "
              "sem leitura dela) o mínimo permitido é maior. Aumente a "
              "velocidade ou use o modo Automático.");
      if (fb.kind == FanKind::HwmonPwm) {
        applyHwmonFan(fb, cmd, [](const fs::path &p, const std::string &v) {
          writeAttribute(p, v, false);
        });
        std::cout << "Modo da ventoinha confirmado pelo driver. Confira as RPM "
                     "na Visão geral.\n";
        return 0;
      }
      applyLinuwuFan(fb, cmd, [](const fs::path &p, const std::string &v) { writeAttribute(p, v, false); });
      std::cout << "Comando enviado. Confira a rotação informada pelos "
                   "sensores.\n";
      return 0;
    }
    if (cmd == "governor-performance" || cmd == "governor-powersave" || cmd == "governor-balanced") {
      auto settings = cpuPowerSettings(cmd == "governor-powersave" ? "eco" :
                                       cmd == "governor-balanced" ? "auto" : "performance");
      if (settings.empty()) throw std::runtime_error("Política de CPU indisponível para este modo.");
      applyPowerSettings(settings, [](const fs::path &attribute, const std::string &next) {
        if (fs::canonical(attribute) != attribute)
          throw std::runtime_error("Interface de energia da CPU inesperada.");
        writeSysfs(attribute, next);
      });
      std::cout << "Política de energia da CPU confirmada.\n";
      return 0;
    }
#endif
#ifndef OPENSENSE_FAN_ONLY
    Control c = protection();
    if (c.path.empty())
      throw std::runtime_error("Controle não disponibilizado pelo driver. "
                               "Nenhuma alteração realizada.");
    if (c.standard && cmd == "battery-on") {
      auto start =
          number(read(c.path.parent_path() / "charge_control_start_threshold"));
      if (start && *start >= 80)
        throw std::runtime_error(
            "O limite de início de carga já é 80% ou maior. Ajuste o "
            "gerenciador de bateria existente antes de ativar a proteção.");
    }
    auto value = commandValue(cmd, c.standard);
    writeAttribute(c.path, value, true);
    if (read(fs::canonical(c.path)) != value)
      throw std::runtime_error(
          "A escrita foi enviada, mas o driver não confirmou o valor "
          "solicitado. Consulte o estado exibido; a configuração pode ter "
          "mudado parcialmente.");
    std::cout << "Proteção confirmada pelo driver.\n";
    return 0;
#else
    // O binário de resfriamento não contém código de GPU nem de bateria.
    throw std::runtime_error("Operação fora do controle de resfriamento.");
#endif
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
