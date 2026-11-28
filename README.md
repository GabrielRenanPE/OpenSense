<p align="center"><img src="opensense.svg" width="90" alt="Logo OpenSense com shuriken"></p>

# OpenSense · 0.6.6 beta — revisão 2

**Mais controle sobre seu notebook Acer no Linux, preservando a configuração que já funciona.**

Aplicativo nativo em **C++17 e Qt6**, exclusivamente dark e independente do KDE. Projeto de Gabriel Renan, sem vínculo oficial com a Acer.

[Instalar](docs/INSTALACAO.md) · [Atualizar](docs/ATUALIZACAO.md) · [Compatibilidade](docs/COMPATIBILIDADE.md) · [Driver](drivers/README.md) · [Recuperação](docs/RECUPERACAO.md) · [Testes](VALIDACAO.md) · [Publicar no GitHub](docs/PUBLICAR_NO_GITHUB.md)

A revisão 2 corrige a falha dos testes de manutenção ao instalar como usuário comum. Os controles, o driver 0.1.0 e a exigência de propriedade root dos arquivos instalados foram preservados. Não execute o instalador inteiro com sudo nem pule os testes para contornar a falha da candidata inicial.

## Atualização rápida

Feche o OpenSense anterior, inclusive na bandeja, e execute na pasta extraída:

```bash
bash install.sh --dry-run
bash install.sh
opensense
```

**A instalação padrão atualiza somente o aplicativo, seus auxiliares e a política Polkit. Não reinstala o driver, não regenera initramfs e não requer reinício.** `--app-only` continua como opção equivalente. O driver existente `acer-wmi-opensense/0.1.0` foi preservado.

Dependências e instalação limpa estão no [guia](docs/INSTALACAO.md). A instalação do driver é uma manutenção separada, com plano e autorização explícitos; se ele já funciona, não é preciso executá-la.

## Recursos

| Área | Recursos | Disponibilidade |
| --- | --- | --- |
| Ventoinhas | Eco, Automático, Desempenho e Manual 25–100%; RPM, estados por canal e retorno ao Automático | Interfaces Acer de PWM/perfil térmico ou Linuwu compatível |
| Monitoramento | Temperatura, utilização, memória e sensores | Dados expostos pelo Linux; consulta NVIDIA opcional |
| GPU | Suspensão automática, NVIDIA sempre disponível e estado real de suspensão | Acer híbrido com NVIDIA dedicada e driver com suporte a runtime PM |
| Bateria | Carga, saúde estimada, ciclos, estado e proteção em 80% | power_supply e limite padrão ou acer-wmi-battery existente |
| Interface | Dark, logo shuriken, navegação, bandeja e configurações | Qt6, sem navegador embutido |
| Animações | Folha, robô, foguete e pessoa nas ventoinhas; carga e proteção da bateria | Redução de movimento e pausa quando ocultas |
| Sobre | História do projeto, GitHub e LinkedIn do criador | Incluído |

As animações são ilustrativas. PWM solicitado não comprova rotação física; confira RPM. O limite Manual depende da temperatura na aplicação: 25–100%, mínimo 40% sem temperatura ou a partir de 70 °C e 70% a partir de 85 °C. **Não há supervisão térmica contínua nem garantia de retorno ao Auto após travamento, suspensão ou encerramento forçado.** A saúde da bateria é uma estimativa do controlador; a proteção não descarrega uma bateria já acima de 80%.

## Modos de resfriamento e energia

| Modo | Perfil de energia | NVIDIA dedicada |
| --- | --- | --- |
| Eco | Economia | Suspensão permitida quando ociosa |
| Automático | Equilibrado | Suspensão permitida quando ociosa |
| Desempenho | Desempenho | Mantida disponível |
| Manual | Mantém o perfil atual | Mantém a política atual |

Abra **Modo gráfico** para ajustar somente a política da NVIDIA ou ver o estado informado pelo kernel. A placa pode continuar ativa enquanto um aplicativo ou monitor depende dela. A consulta de temperatura e uso da NVIDIA fica pausada durante a suspensão automática para evitar reativar a placa. O controle funciona em uma sessão já configurada para gráficos híbridos.

Fechar a janela ou escolher **Sair** na bandeja encerra o processo. Se as ventoinhas estão em Manual, a janela oferece voltar ao controle do firmware antes de sair.

## O que mudou nesta beta

- Escritas de ventoinhas recuperam PWM e modo anteriores de cada canal, com leitura de confirmação; divergências ficam visíveis.
- Retorno ao Automático tenta todos os canais e informa quando não foi confirmado.
- Instalação do aplicativo independente do driver, cópias verificadas, diário e recuperação de falhas intermediárias.
- Driver já instalado é reconhecido; manutenção explícita com plano ligado ao estado do sistema.
- Os controles gráficos da janela usam a política de energia da NVIDIA em tempo de execução. A manutenção legada com EnvyControl continua disponível pela CLI.
- Operações que não podem ser verificadas são recusadas antes da escrita.

O incidente de boot relatado envolveu versões divergentes do Limine e foi resolvido por manutenção do sistema. **Não foi demonstrado que o OpenSense causou o Kernel Panic.** Esta versão corrige riscos encontrados no código e acrescenta prevenção; não instala executáveis EFI nem altera BootOrder. Leia a [auditoria](docs/AUDITORIA_0.6.6.md).

## Interface

![Resfriamento](preview/resfriamento.png)

Captura real do Qt em ambiente sem hardware Acer; leituras ausentes refletem esse ambiente. [Bateria](preview/bateria.png) · [Sobre](preview/sobre.png).

## Compatibilidade desta candidata

O driver incluído continua restrito ao **Nitro ANV15-51, x86_64, kernel 7.3.x**. Há relato anterior de funcionamento físico em 7.3.0-4-cachyos e evidência fornecida de DKMS/PWM em 7.3.1-1-cachyos. Isso não valida todos os kernels 7.3 nem outros modelos. LTS 6.18 mantém o módulo da distribuição.

A manutenção sensível desta beta aceita layouts regulares conhecidos de **Limine + mkinitcpio do CachyOS**, ou presets literais de mkinitcpio sem integração concorrente detectada. Dracut isolado, configurações ambíguas e UKI não têm verificador implementado e são recusados nessas operações. A instalação do aplicativo permanece independente dessas ferramentas.

O adaptador de manutenção gráfica legado exige o fonte instalado do EnvyControl **3.5.2** com o SHA-256 auditado, indicado em [compatibilidade](docs/COMPATIBILIDADE.md). Outras implementações não são executadas às cegas. Esse limite não remove monitoramento nem outros controles.

## Permissões

A GUI roda como usuário normal. Após a instalação administrativa inicial, a política Polkit permite que uma sessão local ativa controle ventoinhas, energia da NVIDIA e proteção da bateria sem senha. O power-profiles-daemon, quando disponível, segue a política da distribuição. Os ajustes da interface são aplicados em tempo de execução. A manutenção legada de GPU e driver continua administrativa. Consulte [SECURITY.md](SECURITY.md).

## Desenvolvimento

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
./build/opensense
```

Qt6 Widgets/Test, C++17, CMake e Python3 são necessários. Python (biblioteca padrão) é usado somente na manutenção e nos testes; a interface continua C++/Qt. Os testes usam diretórios temporários e executores simulados para operações sensíveis. Veja [VALIDACAO.md](VALIDACAO.md) para resultados e limites; nenhuma validação física desta beta é presumida.

## Como nasceu

O OpenSense nasceu da dificuldade de encontrar, no Linux, o suporte que eu esperava para controlar as ventoinhas, gerenciar a bateria e acessar os recursos do meu notebook Acer. Decidi reunir esses controles em uma ferramenta leve e agradável. Uma solução para uma necessidade pessoal se tornou um projeto para compartilhar com outras pessoas, respeitando os limites de cada hardware e driver.

— Gabriel Renan Silva Martins Guimarães · Engenharia da Computação, UFRPE/UABJ

[GitHub](https://github.com/GabrielRenanPE) · [LinkedIn](https://www.linkedin.com/in/gabrielrenan-computer-eng/)

GPL-2.0-or-later. Preserve [LICENSE](LICENSE), [NOTICE.md](NOTICE.md) e os avisos dos autores do driver.

A sincronização de imagens e a troca de GPU também são recusadas quando há hooks executáveis externos de boot/pós-geração sem validação nesta beta. Eles são preservados. Consulte a seção de hooks em [compatibilidade](docs/COMPATIBILIDADE.md).
