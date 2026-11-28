# Solução de problemas

| Sintoma | Ação |
| --- | --- |
| `cmake: comando não encontrado` | Instale as dependências do guia; nenhum aplicativo é instalado se o build falhar |
| `opensense: comando não encontrado` | Confirme sucesso de `bash install.sh` e /usr/local/bin no PATH; o script não deve ser chamado com sudo no início |
| Manual indisponível, mas RPM existe | RPM não implica PWM; consulte Ajuda e `bash drivers/status.sh`. Preserve um driver já funcional |
| Canais divergentes / sem confirmação | Leia cada canal e use Retornar ao Automático; não assuma que o primeiro representa ambos |
| Alteração falhou e menciona recuperação | Leia o estado confirmado, confira RPM/temperatura e siga RECUPERACAO.md |
| Um controle da interface pede senha | Confira se a sessão é local e ativa e se foi instalada a política Polkit da versão atual. Perfis do power-profiles-daemon seguem a política da distribuição |
| NVIDIA segue ativa em Eco | Confira o estado em Modo gráfico. Aplicativos e monitores ligados à NVIDIA podem impedir a suspensão |
| Plano mudou | Outro estado foi detectado; gere e revise um novo plano |
| Driver já corresponde ao pedido | É um resultado sem manutenção; atualize só o aplicativo |
| EnvyControl não validado na manutenção legada | Implementação diferente da auditada; nenhuma troca é enviada. Não edite o hash para contornar |
| Integração de imagens desconhecida | Operação sensível bloqueada; não escolha gerador pela simples presença do executável |
| Hook ausente / geração não confirmada | Não reinicie com imagem parcial; preserve hooks existentes e siga o guia de recuperação |
| Pacman ocupado | Aguarde a transação legítima. O OpenSense não remove db.lck |
| UI duplicada durante animações | Teste a opção Reduzir animações e registre versão/contexto. A regressão de navegação e frames é testada automaticamente |

Consultas relevantes, sem escrita de hardware ou manutenção de boot:

```bash
bash install.sh --doctor
bash drivers/status.sh
```

O relatório pode conter caminhos e configuração local. Remova dados pessoais antes de compartilhar. O botão “Verificar ambiente” acrescenta informações de módulos, PWM, serviços e integração ao diagnóstico exportável. Em uma ESP sem acesso de leitura, um plano detalhado pode exigir sudo somente para consultar as imagens.

[Compatibilidade](COMPATIBILIDADE.md) · [Recuperação](RECUPERACAO.md)
