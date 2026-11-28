# Auditoria e decisões da 0.6.6 beta

## Base e atribuição do incidente

A revisão parte do OpenSense enviado pelo criador, que declarava versão 0.6.0 e já continha uma revisão de segurança não lançada. A versão solicitada para esta entrega é **0.6.6 beta**. Todas as páginas, animações, modos, monitoramento, bateria e proteção existentes foram mantidos.

O relato do incidente de 02/11/2026 mostrou inicialização normal pelo EFI Limine atualizado e recuperação após igualar o fallback antigo. Isso sustenta a relação com o caminho EFI alternativo; não prova a falha interna do carregador nem que o OpenSense criou a divergência. Esta revisão não anuncia uma correção de Kernel Panic atribuível ao OpenSense.

## Operações encontradas e tratamento

| Componente anterior | Influência possível | Tratamento nesta beta |
| --- | --- | --- |
| install.sh sem argumentos | Instalava aplicativo e tentava instalar driver no modelo alvo | Padrão somente aplicativo; driver explícito |
| drivers/common.sh | Escolhia gerador pela ordem de executáveis presentes | Fluxo substituído por identificador limitado de integração e artefatos verificáveis |
| DKMS add/build/install | Registra módulo externo que passa a ser selecionado em lugar do módulo do pacote | Compatibilidade, fontes, origem, versão, callbacks, plano e diário; nenhuma recarga automática |
| depmod | Altera resolução/dependências do kernel alvo | Limitado aos kernels envolvidos; seleção conferida |
| Arquivos modprobe.d/modules-load | Opções globais influenciam também LTS e carregamento no boot | Novas instalações não os criam; atualização preserva existentes; remoção só com marcador e plano de imagens afetadas |
| Regeneração initramfs após driver | Pode publicar imagem incompleta ou afetar mais kernels | Somente se necessária e autorizada; verificação de conteúdo, publicação, kernel e hash conhecido |
| Remoção DKMS --all | Retira esta versão dos kernels registrados | Continua explícita; backups de configs e diário; falha parcial não é anunciada como reversão completa |
| EnvyControl CLI | Altera modprobe/udev/Xorg/serviço NVIDIA e regenera imagens por heurística própria | Adaptador do fonte exato auditado, plano, destinos limitados, confirmação de serviço/imagens e tentativa de recuperação |
| GPU: sucesso do processo | Saída zero podia acompanhar falha interna de geração | Estado e artefatos são verificados antes do sucesso |
| Auxiliares durante uso | Escritas em PWM, perfil e proteção da bateria | Mantidas, com limites e leitura; não instalam driver nem mexem em EFI |
| GPU/bateria | Autenticação administrativa | Mantida; ação Polkit sem senha continua exclusiva do resfriamento |
| bootloader/EFI/efibootmgr | Nenhuma operação encontrada nos scripts revisados | Não foi acrescentada funcionalidade de manutenção EFI |

A configuração DKMS preservada mantém AUTOINSTALL para atualizações futuras da série permitida. Os hooks da distribuição e callbacks locais podem influenciar imagens fora da execução do instalador; detectar presença não elimina esses efeitos externos.

## Defeitos corrigidos com evidência no código

- Recuperação de ventoinhas que não preservava todos os setpoints Manuais por canal.
- Resumo de múltiplos canais baseado em leitura insuficiente para representar divergências.
- Retorno Auto que podia parar no primeiro erro e produzir comunicação incompleta.
- Manutenção de driver acoplada à instalação normal e repetida sem necessidade.
- Seleção de gerador por disponibilidade e confirmação insuficiente de publicação de imagens, incluindo caminho EnvyControl.
- Cópias do aplicativo sem conjunto de backups/manifesto/verificação transacional equivalente.

A revisão de segurança anterior também foi incorporada: conversões numéricas limitadas, pkexec confiável por caminho, erros como texto puro, auxiliar de resfriamento sem GPU/bateria e hardening dos binários.

## Prevenção acrescentada

Planos ligados a estado, montagem e configurações; recusa de implementações não verificadas; locks respeitados; árvores sem symlinks; detecção de conflitos e callbacks; diário com recuperação parcial explícita; documentação de limites. São medidas preventivas e não prova de que esses riscos causaram o incidente relatado.

## Limites e pendências

O código do driver 0.1.0 não foi alterado nesta entrega. Não houve build contra headers reais do CachyOS, instalação DKMS real, mudança GPU real, escrita PWM/bateria, boot, VM de kernel ou teste Plasma/Wayland. Esses resultados não podem ser inferidos de mocks. A candidata precisa da [validação controlada](VALIDACAO_NO_NOTEBOOK.md) antes de ser promovida além de beta. Resultados reproduzíveis em [VALIDACAO.md](../VALIDACAO.md).

### Efeito indireto confirmado na revisão da integração

O wrapper Limine fornecido chama `run_boot_hooks pre/post` e `limine-entry-tool`, inclusive para publicar entradas/hashes e tratar entradas legadas. A documentação primária também descreve hooks capazes de alterar/assinar EFI. mkinitcpio possui pós-hooks de geração. Esses pontos passaram a ser inventariados e a presença de executáveis não validados bloqueia a sincronização nesta beta. Não se apaga nem ignora o hook para passar na checagem. As entradas de kernel atualizadas pela integração e os hooks de construção do sistema são influências indiretas documentadas; não se promete isolamento de todo código administrativo local.
