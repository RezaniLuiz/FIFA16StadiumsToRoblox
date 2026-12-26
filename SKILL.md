---
name: fifa16-stadiums-to-roblox-studio
description: Converte estádios do FIFA 16 (jogo base e mods como FIFA Friends GOAT, StadiumGBD e Stadium Server) em modelos texturizados para o Roblox Studio, passando pelo Blender. Lê os arquivos .rx3 e pacotes .rar, gera GLB, PNG e .blend, remove o exterior, respeita o limite de 20 mil triângulos por malha e orienta a importação e a conferência no Studio. Use sempre que alguém falar em levar, extrair, converter ou importar estádio, arena ou campo do FIFA para Roblox ou Blender, mencionar model.rx3, texture_day.rx3, stadium_N.rx3 ou StadiumGBD, ou tiver problema com um estádio já convertido (textura faltando, face invisível, pesado demais, envio recusado). Also use for English requests such as "convert FIFA 16 stadiums to Roblox" or "extract rx3 stadium textures".
---

# FIFA16 Stadiums to Roblox Studio

Os `.rx3` de estádio do FIFA 16 não são criptografados. O conversor em `scripts/` já lê malha, materiais e texturas; use-o em vez de escrever outro leitor.

Fale no idioma da pessoa.

## Requisitos

- Windows 10 ou 11 (usa o `tar.exe` do sistema para abrir `.rar`).
- Blender em `Program Files\Blender Foundation` (testado no 5.3). O conversor usa o Python que vem nele; não instale Python.
- A própria cópia do FIFA 16 da pessoa. A skill não traz arquivos do jogo; não procure nem baixe por ela.
- Roblox Studio, para a etapa final.

## 1. Achar o estádio

Copie a pasta `scripts/` para a pasta de trabalho da pessoa e rode de lá, porque a saída vai para `saida\` na pasta atual:

```powershell
.\scripts\CONVERTER.bat "Maracana" "Arena MRV" --listar
```

- O jogo é localizado sozinho. Se não for, passe `--jogo "D:\Pasta do FIFA"`.
- A busca ignora acentos, aceita parte do nome e `*` (`"BRA - *"`). Os pacotes costumam ser `PAÍS - Nome`; os do jogo base são `stadium_N`.
- Sempre liste antes. Os nomes enganam: o estádio do Napoli aparece como "San Paolo" (nome antigo), e "ARG - Diego Armando Maradona" é o do Argentinos Juniors. Se houver dúvida real entre dois, pergunte.

## 2. Converter

```powershell
.\scripts\CONVERTER.bat "ITA - Napoli - Stadio San Paolo"
```

Leva em geral de 15 a 60 segundos por estádio e ocupa de 50 a 150 MB. Para muitos, confira o espaço em disco e use `--saida`. O que já foi feito é pulado. A pasta do jogo é só lida.

Sai em `saida\<estádio>\`: `estadio.glb`, `texturas\*.png`, `estadio.blend`, `foto_aerea.png`, `foto_campo.png`, `info.json`.

| Opção | Quando usar |
|---|---|
| `--refazer` | repetir um já convertido |
| `--raio 90` | sobraram casas vizinhas, ou o corte tirou parte do estádio (aumente) |
| `--manter-exterior`, `--manter-arvores` | a pessoa quer o entorno |
| `--sem-gramado`, `--sem-placas` | ela já tem campo ou placas no jogo dela |
| `--max-textura 512` | diminuir memória e tamanho |
| `--noite` | texturas de noite |
| `--fbx` | também gerar FBX |
| `--sem-sombra` | não gravar a sombra do jogo nas cores dos vértices |
| `--dividir-mb 19` | gerar `envio\parte_N.glb` para envio automático |
| `--paralelo 3` | mais de um ao mesmo tempo (padrão 2) |

## 3. Conferir antes de entregar

**Abra as duas fotos.** Um "OK" no terminal só diz que o arquivo foi gerado. As fotos usam as mesmas regras do Roblox (esconde o verso das faces e respeita transparência), então mostram buracos que apareceriam lá. Procure piso ou cobertura sumindo, texto espelhado, plano branco sobre o gramado e cidade sobrando. Causas em `references/solucao-de-problemas.md`.

Leia `info.json` e avise sobre o peso. Referência: 100 a 230 mil triângulos é razoável; acima de 400 mil tende a pesar em celular. Remover o exterior ajuda muito quando ele existe (Arena MRV: 374 mil para 218 mil) e quase nada quando o peso está no próprio estádio (Napoli: 721 mil para 670 mil).

Avise também o que não vem: torcida, cadeiras individuais, imagem de telões e anúncios de LED. O jogo coloca isso em tempo real. O gramado com linhas é gerado pelo conversor pelo mesmo motivo.

## 4. Levar para o Roblox Studio

Leia `references/roblox-studio.md` antes desta etapa. O essencial:

- **Teste em um mapa vazio**, nunca direto no jogo publicado da pessoa. Veja qual mapa está aberto antes de qualquer ação.
- Caminho mais simples: a pessoa usa o Importer com `estadio.glb`, **Scale Unit = Stud** e **Ignore Vertex Colors** desligado.
- O envio automático cria assets **permanentes** na conta dela. Só com autorização clara, e a pasta precisa estar aprovada por ela no Studio. Se o Studio recusar, não copie arquivos para contornar; use o Importer manual.

## 5. Avisar sobre direitos e regras

Diga isto uma vez, antes de a pessoa publicar: os modelos são da EA e de modders, e trazem escudos e patrocinadores reais, inclusive **casas de apostas**, que o Roblox não permite. Recomende trocar essas texturas (estão em `texturas\`) e obter permissão dos autores. Não redistribua os modelos convertidos nem os inclua ao compartilhar esta skill.

## Referências

- `references/roblox-studio.md`: importação manual e automática, conferência e remontagem das partes.
- `references/solucao-de-problemas.md`: sintomas, causas e correções.
- `references/formato-rx3.md`: estrutura dos arquivos; leia só para alterar o leitor.
