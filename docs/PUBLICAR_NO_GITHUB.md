# Atualizar o GitHub · OpenSense 0.6.6 beta

O pacote contém os fontes completos; nenhum push, tag ou release foi enviado automaticamente. Use o repositório existente e preserve seu histórico. Não envie apenas o ZIP no lugar dos fontes.

## 1. Preparar a cópia local

Se já tem o clone, entre nele e confira alterações locais antes de copiar a atualização:

```bash
cd /CAMINHO/DO/SEU/OpenSense
git status
git remote -v
```

Se ainda não tem um clone, crie-o em outra pasta (confirme que o nome do repositório é esse):

```bash
git clone https://github.com/GabrielRenanPE/OpenSense.git
cd OpenSense
```

Extraia `OpenSense-0.6.6-beta-r2.zip` separadamente. Copie **o conteúdo** de `OpenSense-0.6.6-r2/` para a raiz do clone, incluindo `.github`, `.gitignore`, `.gitattributes` e `.editorconfig`. Não substitua/remova `.git`, não copie build, arquivos .ko nem diagnósticos pessoais. No Dolphin, Alt+. mostra arquivos iniciados por ponto.

Arquivos de código não presentes no novo pacote podem ser trabalho seu; revise antes de apagar qualquer um. Não reinicie o histórico com git init sobre o clone e não use force push para resolver divergências.

## 2. Testar e revisar

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
git diff --stat
git diff --check
git status --short
```

A execução de testes não instala o driver. Confira também VALIDACAO.md e a validação controlada no notebook. Não marque testes físicos como realizados se apenas os automatizados passaram.

## 3. Autenticação

Se necessário, instale `git` e `github-cli` pelo gerenciador da distribuição. Autentique pelo navegador:

```bash
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
gh auth status
```

Confirme a conta GabrielRenanPE. Não use a senha comum como senha Git por HTTPS, não coloque token no código nem o compartilhe. Configure nome/email localmente se necessário; use o email de commit/noreply que o GitHub mostra nas suas configurações, sem inventar identificador numérico.

## 4. Commit e envio

```bash
git add .
git diff --cached --stat
git diff --cached --check
git commit -m "Prepare OpenSense 0.6.6 beta: fan recovery and safe maintenance"
git push origin main
```

Use a branch real se ela não se chama main. Se o push for recusado porque o remoto avançou, busque e integre as mudanças antes de tentar novamente; não sobrescreva o remoto. O .gitignore ajuda, mas revise para não enviar dados pessoais ou artefatos de compilação.

Na aba Actions confira “Build e testes”. O workflow foi atualizado; sua execução no GitHub precisa passar antes da publicação. Ele testa o aplicativo e mocks, não instala nem valida o módulo no Acer.

## 5. Criar a pre-release

Depois da revisão, CI e validação disponível, confirme que `v0.6.6` ainda não existe e crie a tag:

```bash
git tag -a v0.6.6 -m "OpenSense 0.6.6 beta"
git push origin v0.6.6
gh release create v0.6.6 --verify-tag --prerelease --title "OpenSense v0.6.6 — beta" --notes-file docs/RELEASE_v0.6.6.md
```

Não substitua uma tag publicada. O GitHub fornece ZIP/tar de fontes da tag, incluindo drivers, docs e licenças. Não anexe .ko da sua máquina. O texto da release descreve os limites desta candidata e não atribui o incidente de boot ao OpenSense.

## Se ainda não houver repositório

Crie um repositório vazio chamado OpenSense na conta correta, sem gerar README/licença adicionais. Na pasta extraída, `git init -b main`, configure nome/email, faça o primeiro commit revisado e adicione o remoto correto antes do push. Prefira o fluxo acima de clone quando já existir qualquer histórico remoto.

Descrição sugerida: `Native Linux control center for compatible Acer laptops: fans, battery protection and GPU modes. C++ / Qt6.` Tópicos: linux, acer, nitro, fan-control, battery, qt6, cpp, cachyos, dkms. Licença GPL-2.0-or-later; preserve NOTICE e avisos originais do driver.

Revisão 2: se a tag v0.6.6 já tiver sido publicada, não a mova nem sobrescreva. Publique a revisão em uma nova tag, por exemplo v0.6.6-beta.2, e use esse mesmo nome nos comandos de push e release. Se v0.6.6 ainda não foi publicada, a candidata revisada pode ser a origem dessa primeira tag. A versão numérica do aplicativo continua 0.6.6.
