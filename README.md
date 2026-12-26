# Conversor de estádios FIFA 16 FIFA FRIENDS GOAT v1 → Roblox

Dê dois cliques em `CONVERTER.bat` e digite os nomes, ou use o PowerShell nesta pasta:

```powershell
.\CONVERTER.bat "Maracana" "Arena MRV"
```

Aceita parte do nome e `*` (ex.: `"BRA - *"`). Os que já foram convertidos são pulados. A pasta do jogo é só lida.

## O que sai em `saida\<estádio>\`

| Arquivo | Uso |
|---|---|
| `estadio.glb` | importar no Roblox Studio (texturas já embutidas) |
| `texturas\*.png` | todas as texturas em PNG |
| `estadio.blend` | editar no Blender |
| `foto_aerea.png`, `foto_campo.png` | conferência rápida |
| `info.json` | triângulos, peças e raio do corte |

`saida\relatorio.csv` resume todos; `saida\erros.txt` lista as falhas da última execução.

## No Roblox Studio

Importe `estadio.glb` pelo Importer com **Scale Unit = Stud** (1 stud = 28 cm; campo de 375 × 243 studs).
Deixe **Ignore Vertex Colors** desligado: é ali que vai a sombra do jogo.

## O que é feito sozinho

- Remove céu, exterior, cidade e árvores; corta pelo contorno real do estádio.
- Junta peças com a mesma textura e divide as que passam de 20.000 triângulos (limite do Roblox).
- Remove vértices e triângulos repetidos.
- Limita os PNG a 1024 px (gramado: 2048 px) e cria o gramado com as linhas, que no jogo é desenhado em tempo real.

## Opções

| Opção | Efeito |
|---|---|
| `--listar` | só mostra o que seria convertido |
| `--refazer` | converte de novo |
| `--raio 120` | corte circular manual, em metros, se sobrar ou faltar algo |
| `--manter-exterior` / `--manter-arvores` | não remove |
| `--max-textura 512` | texturas menores |
| `--noite` | texturas de noite |
| `--fbx` | gera também FBX |
| `--sem-sombra` | sem a sombra do jogo |
| `--sem-blender` | só GLB e PNG, mais rápido |
| `--paralelo 3` | quantos ao mesmo tempo (padrão 2) |
| `--dividir-mb 19` | gera também `envio\parte_N.glb`, para envio automático ao Roblox (limite de 20 MB por arquivo) |
| `--saida D:\Pasta` / `--jogo D:\Pasta` | outras pastas |

## Não incluído

Torcida, cadeiras individuais, imagem dos telões e anúncios das placas de LED: o jogo coloca tudo isso em tempo real.
