# Histórico

## Em desenvolvimento

- Fechar a janela ou sair pela bandeja encerra o aplicativo mesmo quando uma alteração demora a responder.
- Eco, Automático e Desempenho combinam ventilação, perfil de energia e política da NVIDIA. Manual mantém a política de energia atual.
- A aba Modo gráfico mostra o estado da NVIDIA e permite alterar sua política durante a sessão. Eco permite suspensão quando a placa está ociosa.
- O Polkit autoriza o controle de energia da NVIDIA e a proteção da bateria em sessão local ativa após a instalação administrativa.

## 0.6.6 — beta · 2026-11-02

### Revisão 2 da candidata

- Corrigida a simulação de propriedade dos arquivos nos testes de instalação/reinstalação: arquivos temporários pertencentes ao usuário que executa os testes representam root somente no sistema virtual de testes.
- A validação real continua exigindo proprietário uid 0 e modos corretos. Nenhum teste foi removido, pulado ou executado via sudo como solução.
- Acrescentados casos de proprietário não-root recusado na instalação real, ator de testes UID 1000 e reparação de modo incorreto. Manutenção: 47 testes.
- CI exige execução dos testes como usuário não-root. Sua execução no GitHub continua pendente.
- Correção restrita ao adaptador de metadados, testes, CI e documentação; driver, GUI e operações de boot preservados.

### Alterações da candidata inicial

- Ventoinhas: snapshot de modo/PWM por canal, recuperação e confirmação após falha, divergências visíveis, botão Retornar ao Automático e tentativa em todos os canais.
- Instalação padrão somente do aplicativo, estágio/hash/backup/manifesto, migração da versão anterior e reversão de cópias com falha.
- Driver 0.1.0 preservado; instalar/remover somente por plano explícito; reconhecimento de instalação existente evita manutenção repetida.
- Integração e montagem identificadas antes de operações sensíveis; sincronização de imagens condicionada à necessidade e autorização; inspeção de conteúdo, publicação, kernel e hash Limine conhecido.
- GPU: revisão do plano na GUI, adaptador do EnvyControl auditado, configurações e serviço verificados, backups e recuperação com estado parcial explícito.
- Diagnóstico de ambiente somente de leitura em Ajuda e CLI.
- Testes simulados de instalação, atualização, recuperação e falhas; regressão dos controles e da interface.
- Guias de instalação, atualização, compatibilidade, recuperação, auditoria, validação controlada e publicação.
- Incorporada a revisão de segurança listada abaixo. Não houve alteração do código operacional do driver nem evidência de causalidade do OpenSense no incidente de Kernel Panic relatado.

## Revisão de segurança incorporada à 0.6.6

- Conversões numéricas de valores lidos do sysfs (PWM, RPM, capacidade da bateria) agora são limitadas antes do `int`, evitando comportamento indefinido se um driver devolver um valor absurdo.
- O aplicativo chama o `pkexec` por caminho absoluto verificado (root, sem escrita de grupo/outros) em vez de usar o primeiro `pkexec` do `PATH`.
- Mensagens de erro vindas do auxiliar são exibidas como texto puro, nunca interpretadas como HTML.
- O binário `opensense-fan-helper` é compilado sem o código de GPU e de bateria; o teste de escopo passou a verificar isso.
- Binários com canário de pilha, RELRO completo (`-z relro -z now`) e PIE, quando o compilador suporta.
- `drivers/install-driver.sh` recusa uma árvore de fontes com links simbólicos antes de copiá-la para `/usr/src`.
- Novos testes: valores absurdos de PWM/Linuwu e ausência de código de GPU/bateria no auxiliar de resfriamento.

## 0.6.0 — beta

- Animações vetoriais de ventoinhas com folha, robô, foguete e pessoa.
- Estados animados de carga e proteção da bateria.
- Aba Sobre com história do projeto e perfis do criador.
- Pausa de animações em abas ocultas e com redução de movimento.
- Empacotamento público: documentação, GPL-2.0-or-later, créditos, templates e CI. Sem alterações no código operacional do driver.

## 0.5.0

- Correção de sobreposição ao remover opacidade da pilha de páginas.
- Novo layout dark e preservação da seleção do slider durante atualização.
- Auxiliar dedicado e autorização Polkit para resfriamento em sessão local ativa.

## 0.4.1

- Driver ANV15-51 empacotado com DKMS 0.1.0.
- Instalação, status e remoção do módulo específico.

## 0.4.0

- Interface dark com identidade shuriken e movimentos locais.

As versões anteriores fazem parte do desenvolvimento; não se afirma que existam tags públicas correspondentes.
