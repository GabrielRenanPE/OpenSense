# Validação da candidata 0.6.6 beta · revisão 2

Data: 02/11/2026. Resultado no ambiente de preparação: **compilação aprovada e quatro grupos CTest aprovados**. Esta seção diferencia testes executados de validação física pendente.

| Verificação executada | Resultado |
| --- | --- |
| C++17 / Qt6 Widgets e auxiliares, Release, -Wall -Wextra | Compilação aprovada com GCC 12.2, Qt 6.4.2 e CMake 3.25.1 em Linux |
| core | 121 verificações aprovadas |
| cooling-scope | Comandos fora de escopo recusados; código GPU/bateria ausente do auxiliar de resfriamento |
| ui offscreen | Seis páginas, 36 navegações rápidas, resize, hide/show, frames estabilizados e redução de movimento aprovados |
| maintenance | 47 casos unittest aprovados em árvores temporárias, com executores simulados |
| Contrato com fonte real EnvyControl 3.5.2 fornecido | 3 cenários isolados aprovados: integrado, híbrido e geração sem publicação válida |
| Staging CMake (DESTDIR) | Sete arquivos de instalação conferidos em /tmp; sem instalação no sistema real |
| Política Polkit | XML válido; conteúdo e caminho de instalação conferidos |
| Hardening | PIE, GNU_RELRO, BIND_NOW e canário de pilha confirmados por readelf nos três binários |
| Bash | Sintaxe dos seis scripts aprovada |
| Driver incluído | Sete arquivos da árvore 0.1.0 idênticos aos do pacote fornecido; nenhuma mudança operacional no driver |
| Inspeção visual | Resfriamento, Bateria e Sobre renderizados pelo Qt e inspecionados; tema dark sem sobreposição nas capturas |

Saída resumida e comandos estão em `docs/RESULTADOS_TESTES_0.6.6.txt`. A compilação usa bibliotecas de teste extraídas em diretório temporário; nenhuma dependência foi instalada no notebook.

## Cenários exercitados

Núcleo: conversões/limites, sensores, bateria e interfaces de proteção, perfis, validação de comandos, canais diferentes, snapshots Manuais/Auto/mistos/máximo, falhas injetadas nas escritas, restauração por canal, fallback Auto, tentativa de todos os canais e Linuwu. Inclui 16 combinações de estado anterior e ponto de falha de escrita.

Manutenção: instalação limpa, atualização, migração sem manifesto, reinstalação sem cópia desnecessária, falha de cópia no meio com restauração, arquivo modificado preservado na remoção, recusa de remover auxiliares em Manual; driver incompatível, dependência ausente, conflito, lockdown, fontes em symlink, parâmetros conflitantes, callback DKMS, falha de build com registro prévio preservado, falha de depmod, remoção parcial, reconhecimento de driver instalado; lock pacman preservado, plano obsoleto, montagem alterada/ro, configuração de boot alterada, integração desconhecida, falta de /init, hash Limine errado, retorno zero sem imagem publicada; GPU em ambos os modos, fonte desconhecido, hardware incompleto, serviço não confirmado, geração falha com restauração de configurações, hooks externos recusados sem serem desativados.

Interface: estados folha/robô/foguete/pessoa, canais sem confirmação, bateria carregando/descarregando/cheia/sem carregar/desconhecida, proteção ligada/desligada/desconhecida; temporizadores param ocultos ou com redução de movimento. Nenhum teste da GUI clica em ações privilegiadas de hardware.

## Reproduzir sem hardware

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
python3 tests/maintenance_test.py
```

Teste opcional de contrato, somente se tiver o módulo EnvyControl com o hash auditado:

```bash
python3 tests/envy_contract.py /usr/lib/python3.14/site-packages/envycontrol.py
```

Ajuste o caminho para o arquivo real existente. O teste confere o hash antes de carregar, redireciona consultas de estado para fixtures e substitui as operações externas. Não inclui nem baixa o fonte EnvyControl. O CTest padrão usa mocks e não exige essa dependência.

## Ainda não executado nesta beta

- Escrita real de PWM, RPM sob diferentes velocidades, estabilidade térmica e retorno Auto no Acer.
- Alternância real de GPU, bateria/proteção, convivência WMI e autorização Polkit em sessão Plasma/Wayland.
- Compilação do módulo contra headers CachyOS 7.3.1, instalação/remoção DKMS real, geração real de initramfs e comportamento após atualização do kernel.
- Boot de kernels/snapshots, EFI, VM de kernel e execução do workflow nos servidores GitHub.

Os testes de conteúdo de imagens usam fixtures de listagem e publicação; não geram um initramfs real nem provam inicialização. O funcionamento físico anterior do driver e da bateria é evidência histórica, não validação automática da versão 0.6.6. A próxima etapa é o [roteiro controlado no notebook](docs/VALIDACAO_NO_NOTEBOOK.md), sem simular falha de boot ou reinstalar um driver já funcional.

## Correção após o relato de instalação como usuário comum

Na candidata inicial, os dois testes de reinstalação esperavam arquivos temporários com uid 0, embora fossem criados pelo usuário que executava o teste. A validação anterior tinha sido executada como root e não revelou a diferença. O relato do criador mostrou as duas asserções de `noop` falhando antes da cópia privilegiada.

A reprodução isolada simulando `st_uid=1000` nas fixtures provocou exatamente as mesmas duas falhas no código anterior. A correção introduz um adaptador nativo de metadados e uma classe de sistema virtual exclusiva dos testes. Somente os arquivos do ator de testes são representados como root no sistema virtual. Na plataforma real, `app_plan` continua exigindo uid 0 e os modos previstos.

Depois da correção: 47 testes de manutenção aprovados no ambiente nativo e os mesmos 47 aprovados com metadados/ator UID 1000 simulados; quatro grupos CTest aprovados; três cenários de contrato EnvyControl em fixtures aprovados. Novos casos garantem que arquivos reais com proprietário incorreto continuam marcados para reparação e que modos incorretos não são aceitos.

Este ambiente expõe apenas UID 0, e não permitiu criar um processo com outro UID real. Portanto, a reprodução com UID 1000 foi uma simulação de metadados/ator, não uma execução real com credenciais de usuário comum. O workflow agora verifica explicitamente que os testes não rodam como root no GitHub; essa execução remota segue pendente.

Os registros da candidata inicial foram preservados no arquivo de resultados e a seção REVISÃO 2 contém a nova execução. A correção não muda o driver nem a política de autenticação dos controles.
