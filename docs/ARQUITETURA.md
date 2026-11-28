# Arquitetura · 0.6.6 beta

## Aplicativo e hardware

`src/main.cpp`: janela Qt Widgets, seis páginas, leituras periódicas, bandeja, configurações, consultas externas e fila de ações. `src/system.hpp`: detecção de interfaces, conversões limitadas, comandos permitidos, estados de canais e operações verificadas. `motion.hpp`, `design.hpp` e `status_art.hpp`: identidade dark, componentes e animações vetoriais locais, sem navegador embutido.

Eco, Automático e Desempenho devolvem ao firmware as ventoinhas que estiverem sob controle manual. Em seguida, aplicam o perfil de energia pelo power-profiles-daemon quando disponível e sincronizam o perfil Acer quando necessário. A política de CPU pode ser aplicada diretamente pelo cpufreq na ausência do serviço ou em caso de falha com o perfil Acer como alternativa. Eco e Automático permitem a suspensão da NVIDIA e Desempenho mantém a placa disponível. Uma falha interrompe a fila, e a interface informa as configurações já confirmadas. Manual mantém os ajustes de energia.

O snapshot de recuperação mantém modo e PWM de **cada canal**. Em Auto, PWM pode refletir o firmware e não é tratado como setpoint Manual. Em falha, tenta restaurar valores Manuais e modos anteriores e os lê novamente. Se não confirmar, tenta Auto em todos os canais. Auto não é revertido para Manual quando outro canal falha.

## Privilégios

A GUI roda como usuário. Os dois auxiliares Polkit para sessão local ativa aceitam operações fixas. O de resfriamento controla PWM, perfil térmico Acer e políticas do cpufreq. O de energia confirma a proteção de bateria pelo driver e ajusta `power/control` da NVIDIA secundária, incluindo funções PCI associadas quando permite a suspensão. A interface lê `runtime_status` para mostrar o estado real e pausa consultas à NVIDIA quando a placa pode suspender.

A manutenção gráfica legada usa `opensense-helper` com autenticação administrativa e encaminha `gpu-plan` e `gpu-apply` ao script validado. Python é chamado com `-I` e ambiente limitado.

Ao fechar, a GUI para os temporizadores, cancela as consultas e descarta comandos pendentes. Uma escrita já iniciada tem até três segundos para responder antes de a interface sair. O auxiliar pode completar a operação depois que a janela fechar.

## Manutenção

`maintenance/opensense_maintenance.py` usa Python3 e biblioteca padrão. É separado do ciclo de atualização dos sensores. CLI real não aceita raiz simulada, executores arbitrários ou comando de shell. `Platform`/`Runner` injetáveis existem na API interna para testes isolados.

- Planos são JSON legível, selado por SHA-256 dos fatos relevantes. A aplicação refaz o plano sob lock e recusa ID divergente.
- Instalação do aplicativo: build/testes como usuário, estágio CMake, lista fixa de sete arquivos, cópia temporária + rename, hashes, manifesto e backups. Nenhum gerador de boot.
- Driver: fontes 0.1.0 preservadas, registro DKMS conhecido, compatibilidade e seleção verificados, imagens sincronizadas apenas com necessidade e autorização explícitas.
- GPU: fonte EnvyControl identificado por hash, modos híbrido/integrado preservados; callbacks de escrita/limpeza/geração substituídos por operações limitadas e verificáveis. Não importa `main()` nem usa o gerador genérico da CLI original.
- Diário privado em `/var/lib/opensense/transactions/`, com plano, etapas, hashes e backups. Estados `complete`, `failed-restored` e `partial-recovery-required` diferenciam sucesso, reversão confirmada e recuperação pendente.

Locks do OpenSense serializam suas operações; não impedem todo software externo de atuar simultaneamente. Lock pacman é respeitado e nunca removido. Uma transação de arquivos não torna toda manutenção de DKMS/initramfs atômica. Não há daemon de reparo de boot.

## Verificação de inicialização

A identificação usa evidência do hook Limine/mkinitcpio reconhecido ou preset genérico sem integração concorrente detectada. Confere montagem, imagens, /init, kernel publicado e hash Limine no layout suportado. Também exige mudança verificável na publicação após executar o gerador. Essa verificação é limitada ao layout regular documentado; não audita firmware, executáveis EFI nem todos os drivers necessários ao boot.

## Testes

`tests/core.cpp`: estados e recuperação por canal, limites, bateria, sensores, perfis e comandos. `tests/cooling-scope.cmake`: rejeição de operações fora do escopo dos auxiliares Polkit. `tests/ui.cpp`: navegação, redimensionamento, renderização, animações e saída com uma operação em andamento. `tests/maintenance_test.py`: árvores temporárias e ferramentas simuladas, incluindo falhas de build/cópia/geração. Nenhum desses testes instala driver ou reinicia a máquina. Resultados em [VALIDACAO.md](../VALIDACAO.md).
