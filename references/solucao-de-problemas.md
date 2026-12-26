# Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| "Nenhum estadio encontrado em..." | pasta do jogo não localizada | `--jogo "D:\Pasta"`; ela precisa ter `StadiumGBD` ou `data\sceneassets\stadium` |
| "Blender nao encontrado" | instalado fora de Program Files | ajuste o caminho no início de `CONVERTER.bat` |
| "o pacote nao tem modelo e texturas" | pacote incompleto ou que não é estádio | liste com `tar -tf`; veja os dois layouts em `formato-rx3.md` |
| Sobram casas, ruas ou prédios | construções vizinhas coladas ao estádio | `--raio 90 --refazer`, ajustando |
| Sumiu parte da arquibancada ou torre de luz | corte apertado demais | `--raio 180 --refazer` ou `--manter-exterior` |
| Falta pista ou piso | o piso estava no grupo `Exterior` | `--manter-exterior --raio 130 --refazer` |
| Chão com borda serrilhada por fora | recorte do terreno no contorno | é só visual; cubra com o chão do mapa |
| Arquibancada cinza ou bege | no jogo as cadeiras são objetos separados | esperado; pinte a textura se quiser cor |
| Telões e placas brancos ou cinza | imagem colocada pelo jogo em tempo real | troque o PNG correspondente |
| Faces invisíveis | ordem dos vértices invertida | não inverta pelas normais (veja abaixo) |
| Plano branco sobre o campo | textura transparente tratada como opaca | já filtrado; se voltar, veja `is_invisible` em `estadio.py` |
| FBX sem textura | nó de sombra entre a imagem e o material | já resolvido em `no_blender.py`; prefira o GLB |
| Muito pesado | detalhe do próprio modelo | veja quais peças pesam no `.blend` e use o modificador Decimate nelas |

As falhas da última execução ficam em `saida\erros.txt`; o resumo de todos, em `saida\relatorio.csv`.

## Lições que custaram caro

- **Confie na ordem dos vértices, não nas normais.** Muitos mods têm normais zeradas ou invertidas, mas a ordem original está correta. Corrigir a orientação pelas normais faz pisos e coberturas sumirem.
- **Nome de grupo não basta para tirar o exterior.** Mods põem cidade dentro de `MainStadium`. Por isso o corte segue o contorno das construções ligadas ao campo.
- **`concreteshadow` nem sempre é sombra.** Em alguns mods é a pista de atletismo inteira. Só descarte quando a textura for branca ou transparente.
- **O modo Workbench do Blender engana:** ignora transparência e mostra o verso das faces. Use EEVEE para conferir.
- **Triângulos enormes de terreno atravessam o contorno.** Recorte em vez de apagar, ou o piso em volta do campo some junto.
- **Vegetação** é detectada por textura recortada com mais vermelho que azul no verde, para não apagar o verde de clubes.
