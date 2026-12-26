# Formato RX3 de estádio (FIFA 16, PC)

Tudo little-endian. Implementado em `scripts/rx3.py`.

## Onde ficam

- Pacotes: `StadiumGBD\<nome>.rar` com `model.rx3`, `texture_day.rx3`, `texture_night.rx3`. A pasta interna pode ter outro nome.
- Pacotes antigos: `.../stadium/stadium_N.rx3` com `stadium_N_1_textures.rx3` (dia) e `_3_` (noite).
- Jogo: `data\sceneassets\stadium\`, com os mesmos nomes numerados.
- Não usados: `crowd_*.dat` (torcida), `glare*` (brilhos).

## Cabeçalho

`RX3l`, 8 bytes, `u32` número de seções no offset 12. Depois, 16 bytes por seção: tipo, offset, tamanho, reservado. Cada seção começa com um cabeçalho de 16 bytes. Alguns arquivos podem vir em container `chunkzip` (há suporte no leitor, mas nenhum apareceu nos testes).

| Tipo | Conteúdo |
|---|---|
| `0xC28193F0` | declaração de vértice em texto, ex.: `p0:00:00:0001:3f32 n0:0C:...:3s10n t0:10:...:2f16 t1:14:...:2f16` |
| `0x00587AA1` | vértices: quantidade em +4, stride em +8, dados em +16 |
| `0x005878F4` | índices: quantidade em +4, largura (2 ou 4) em +8, dados em +16 |
| `0x4C9B9EB2` | nomes: quantidade em +4; cada item é tag, comprimento e texto |
| `0x28DA5CE2` | nós (locators) |
| `0x075BD958` | material: shader e pares nome de slot + índice de textura |
| `0x0DC3FFD4` | nome do grupo |
| `0x7E2480EC` | grupo: matriz em +16, quantidade em +112, instâncias de 40 bytes a partir de +120, com malha e material em +32 |
| `0x7A0B60DA` | textura |

As declarações, os vértices e os índices se correspondem pela ordem. Na lista de nomes vêm primeiro os nós, depois as malhas, depois as texturas: o índice do material soma `nós + malhas`.

## Vértices

Posição em centímetros, Y para cima, centro do campo na origem. `t0` é o UV da textura; `t1`, o da sombra (`ambientTexture`). O Roblox aceita só um UV, por isso a sombra é amostrada para as cores dos vértices.

## Texturas

Formato em +5 (0 DXT1, 1 DXT3, 2 DXT5, 3 BGRA, 4 L8, 6 ATI2, 7 ATI1), largura e altura `u16` em +8 e +10, mipmaps em +14. Cada nível tem 16 bytes de cabeçalho (tamanho em +8) e os dados. Se o nome tiver sufixo `.001` e não existir, tente sem ele.

## Grupos e shaders

- Sempre removidos: `Sky`, `CollisionGeometry`, `Weather`, `TournamentDressing`; shaders `sky`, `simpleglow`, `rubbershadow`, `snowpile`.
- Exterior: `Exterior*`.
- Transparência só vale para shaders com `alpha`, `glass`, `banner`, `crest`, `tournament` ou `concreteshadow`. Nos demais o canal alfa tem outro uso.
- `pitch` e `pitchnoline` são coloridos pelo jogo; o conversor gera o gramado.
