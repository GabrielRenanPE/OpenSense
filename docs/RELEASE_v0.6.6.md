# OpenSense v0.6.6 — beta · revisão 2

Candidata voltada à recuperação correta das ventoinhas, separação aplicativo/driver e manutenção verificável. Preserva Eco, Automático, Desempenho, Manual 25–100%, RPM, GPU híbrida/integrada, bateria e proteção 80%, tema dark, animações, configurações e Sobre.

- Snapshot e recuperação de PWM/modo por canal, estados divergentes explícitos e retorno Auto que tenta todos os canais.
- `bash install.sh` atualiza somente o aplicativo; driver funcional 0.1.0 preservado e manutenção separada por plano.
- Instalação com estágio, hashes, manifesto, backups e diário; planos sensíveis invalidados quando o estado muda.
- Verificação de integração/montagem e artefatos produzidos, incluindo a troca gráfica pelo adaptador EnvyControl validado.
- Documentação de atualização, recuperação, compatibilidade, auditoria e testes isolados.

Não foi comprovado que o OpenSense causou o Kernel Panic relatado. Esta versão não instala EFI, altera BootOrder ou remove hooks.

## Atualizar

Feche a versão anterior, extraia os fontes e execute na raiz:

```bash
bash install.sh
opensense
```

Não requer reiniciar para atualizar o aplicativo. Não reinstale o driver por rotina. A manutenção sensível é limitada aos layouts documentados; versões EnvyControl desconhecidas, UKI e integrações sem verificador são recusadas. Confira README, VALIDACAO.md e docs/COMPATIBILIDADE.md.

Testes automatizados e inspeção Qt feitos sem escrita no notebook. A validação física desta beta e a primeira execução do workflow no GitHub continuam pendentes. Publique como **pre-release**. Distribua fontes completos, documentação e licenças; não inclua .ko compilado para outra máquina.

A sincronização de imagens e a troca de GPU também são recusadas quando há hooks executáveis externos de boot/pós-geração sem validação nesta beta. Eles são preservados. Consulte a seção de hooks em [compatibilidade](COMPATIBILIDADE.md).

Revisão 2: corrige as fixtures de proprietário que faziam duas asserções de reinstalação falharem como usuário comum. Testes de manutenção ampliados para 47, com a regra uid 0 preservada na instalação real e execução não-root exigida no CI. Resultados de UID 1000 nesta preparação são simulados; execução física/remota segue pendente conforme VALIDACAO.md.
