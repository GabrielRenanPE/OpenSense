# Compatibilidade · 0.6.6 beta

| Componente | Suporte e evidência |
| --- | --- |
| GUI C++17 / Qt6 | Compilação e testes offscreen Linux; independente do KDE |
| Notebook de referência | Acer Nitro V ANV15-51, i5-13420H, RTX 4050; DMI exato `Acer` / `Nitro ANV15-51` |
| Ambiente do criador | CachyOS, Plasma/Wayland, Btrfs, EFI em /boot, Limine |
| Driver 0.1.0 | Fonte preservado; compilação permitida em 7.3.x x86_64; funcionamento anterior relatado em 7.3.0-4 e estado DKMS/PWM fornecido em 7.3.1-1-cachyos |
| Kernel LTS 6.18.55 | Driver customizado não compilado para essa série; módulo da distribuição permanece |
| Bateria | power_supply; limite padrão ou `acer-wmi-battery/health_mode`; este último já funcionava no equipamento |
| NVIDIA em tempo real | NVIDIA secundária com driver ligado em sistema Acer híbrido. A suspensão depende do driver, do firmware e da ausência de atividade da placa |
| EnvyControl (manutenção legada) | Adaptador restrito ao fonte auditado da versão 3.5.2, em Arch/CachyOS Acer |
| Instalação do aplicativo | Sem dependência de bootloader ou gerador de initramfs |
| Manutenção sensível | Layout regular Limine/mkinitcpio do CachyOS reconhecido pelo hook ativo, ou mkinitcpio com preset literal e sem integração concorrente detectada |
| Dracut isolado, Booster, UKI, layouts ambíguos | Sem verificador implementado: manutenção sensível bloqueada; instalar/usar o aplicativo continua possível |
| Outros modelos/distribuições | Sem teste físico; controles dependem das interfaces detectadas; driver específico não é instalado |

## Energia da NVIDIA durante a sessão

O controle usa `power/control` do PCI e mantém a configuração gráfica da sessão. Em Eco e Automático, o driver pode suspender a NVIDIA quando ela estiver ociosa. A placa pode continuar ativa para atender aplicativos e monitores. A aba **Modo gráfico** mostra a política e o estado de suspensão separadamente. Se um modo integrado legado desabilitou a NVIDIA, a mudança de topologia pertence à manutenção gráfica. [Documentação NVIDIA de Runtime D3](https://download.nvidia.com/XFree86/Linux-x86_64/595.84/README/dynamicpowermanagement.html)

## EnvyControl (manutenção legada)

O adaptador valida o SHA-256 do módulo instalado, não apenas a versão declarada:

```text
7b77b61e48e0a564e199ebd68315ab419ede4b4e9b7c43e7adee7081c55b98c1
```

Foi obtido do `envycontrol.py` fornecido no levantamento do notebook (pacote 3.5.2-2). Reempacotamento, atualização ou fork com bytes diferentes exigem revisão e novos testes. A recusa não significa que a versão seja defeituosa; significa que este adaptador ainda não a validou. Monitoramento e consulta de estado não dependem de autorizar uma troca.

A implementação dos modos híbrido/integrado é mantida. A ferramenta de manutenção substitui os pontos de escrita, limpeza e regeneração por operações verificadas e limitadas aos arquivos previstos. Não chama a CLI original para reconstruir indiscriminadamente todos os presets. Estado configurado é diferente do modo em execução: a troca só entra em vigor depois de reiniciar.

## Verificação das imagens

Antes e depois de uma sincronização, a manutenção verifica montagem gravável e estável de `/boot`, imagem existente, `/init`, conteúdo com o kernel alvo e correspondência do kernel publicado. Para o layout Limine conhecido, verifica também `module_path` com BLAKE2b correspondente. A geração precisa publicar uma imagem confirmável; retorno zero sozinho não basta.

Não é um teste de boot. Não prova disponibilidade de todos os drivers do armazenamento, correção do firmware, estado dos executáveis EFI, todos os snapshots nem execução bem-sucedida de todos os hooks externos. Não altera hashes para contornar falhas. O plano incorpora hashes das configurações e das imagens; se o estado muda, deve ser gerado novamente.

O hook dracut presente junto ao mkinitcpio no sistema relatado é registrado como evidência. Sua presença, isoladamente, não decide qual ferramenta está ativa. Operações diretas do OpenSense não são transações pacman. Para mkinitcpio genérico, integração concorrente detectada causa recusa; o identificador não pretende reconhecer toda configuração Linux.

## Módulos e limites

- RPM disponível não implica PWM gravável. Cada canal tem estado próprio; divergências não são resumidas ao primeiro.
- O módulo externo mantém o nome `acer_wmi`, podendo substituir a resolução do módulo da distribuição no kernel alvo. Não use Linuwu simultaneamente.
- Configurações globais legadas do OpenSense são preservadas na atualização. Elas podem influenciar também o LTS; a nova instalação do driver não cria novas opções globais nem arquivo modules-load.
- `acer_wmi_battery` é separado. Sua presença não é tratada automaticamente como conflito; também não há prova de ausência de toda interferência WMI. A convivência precisa de teste físico.
- Lockdown ativo interrompe nova instalação do driver; não há fluxo de matrícula de chaves ou desativação de Secure Boot.
- Não há supervisor térmico contínuo, persistência garantida de PWM ou limite de bateria, nem recuperação automática após crash/suspensão.

## Hooks externos com efeito em boot

A integração Limine pode executar `/etc/boot/hooks/pre.d` e `post.d`; mkinitcpio pode executar `/etc/initcpio/post` e `/usr/lib/initcpio/post`. Esses pontos podem assinar ou modificar EFI. **Esta beta recusa sincronização/GPU se encontrar um hook executável desses ainda sem validação.** Não o remove, desativa ou contorna. Instalar somente o aplicativo permanece permitido. Driver que não precisa sincronizar imagens não executa esses hooks.

O plano inclui inventário desses caminhos. Os hooks de construção do mkinitcpio, presets e ferramentas locais continuam sendo código administrativo confiado pelo sistema; o OpenSense não os executa em sandbox nem certifica todos os seus efeitos. A integração pode atualizar entradas e hashes em `/boot/limine.conf` ao publicar imagens. Isso é diferente de instalar um executável de bootloader, ação que não é incorporada ao OpenSense.

Referências primárias para os pontos indiretos de execução: [limine-entry-tool](https://gitlab.com/Zesko/limine-entry-tool/-/blob/master/README.md) e [mkinitcpio(8)](https://man.archlinux.org/man/mkinitcpio.8).
