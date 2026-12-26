# Importar e conferir no Roblox Studio

## Importação manual (recomendada)

1. Abra um mapa vazio (Baseplate) e salve.
2. Abra o Importer e cole o caminho completo de `estadio.glb` no campo do nome do arquivo.
3. Use **Scale Unit = Stud**. O GLB já está em studs (1 stud = 28 cm; campo de 375 × 243 studs).
4. Deixe **Ignore Vertex Colors** desligado: a sombra original do jogo vai nas cores dos vértices.
5. Desmarque `Pitch` ou `AdBoard` se a pessoa não quiser gramado ou placas.

Estádios acima de 400 mil triângulos podem deixar o Studio um tempo sem responder.

Testado assim com a Arena MRV: escala, orientação, texturas e transparência chegaram corretas, sem reparo.

## Envio automático (Open Cloud, via ferramentas do Studio)

Ainda não validado de ponta a ponta com estes arquivos: nos testes, o Studio recusou a pasta. Siga a skill `rbx-import-asset` do Studio e observe:

- Peça autorização: Model e Image enviados não podem ser apagados pela API.
- `asset:read` e `asset:write` precisam estar liberados, e a pasta `saida` em **Assistant Settings → MCP Permissions → Local file access**. Confira `upload_directories` em `get_permissions`; se estiver vazio, a pasta não foi salva. Só a pessoa pode aprovar.
- Limite de 20 MB por arquivo. Gere partes com `--dividir-mb 19`.
- Pegue o `userId` no Studio da pessoa (`StudioService:GetUserId()`); nunca use um valor fixo.
- Se a moderação ficar pendente, espere. Reenviar só cria cópias permanentes.

### Remontar as partes

Cada parte pode cair em um lugar diferente. `envio\posicoes.json` traz `nome`, `centro` e `tamanho` (em studs) de cada malha. Para cada parte, escolha uma malha dela, calcule `origem + centro - malha.Position` e mova o modelo inteiro por essa diferença. Use a mesma `origem` em todas:

```lua
-- modelo: Model da parte; nome e centro vêm de posicoes.json; origem: centro do campo no mapa
local malha = modelo:FindFirstChild(nome, true)
if not malha:IsA("MeshPart") then malha = malha:FindFirstChildWhichIsA("MeshPart", true) end
modelo:PivotTo(modelo:GetPivot() + (origem + centro - malha.Position))
```

Confira antes se a parte não chegou girada: compare `Size` com `tamanho` e uma segunda malha com sua posição esperada. Este trecho não foi testado com um estádio real dividido.

## Conferência

Conte peças, texturas e tamanho e compare com `info.json`:

```lua
local m = workspace["NOME DO MODELO"]
local r = {pecas = 0, comTextura = 0, soltas = 0, tamanho = tostring(m:GetExtentsSize())}
for _, d in m:GetDescendants() do
	if d:IsA("MeshPart") then
		r.pecas += 1
		if d.TextureID ~= "" or d:FindFirstChildWhichIsA("SurfaceAppearance") then r.comTextura += 1 end
		if not d.Anchored then r.soltas += 1 end
	end
end
return r
```

- **Peças a menos:** compare nomes com o GLB e pergunte antes de "consertar". Pode ter sido escolha da pessoa.
- **Peças soltas:** ancore, senão caem ao testar.
- **Tamanho 3,57 vezes diferente:** Scale Unit errado.
- **Visual azulado ou lavado:** geralmente é a `Atmosphere` padrão do mapa, não a textura.
- Tire uma foto aérea e uma de dentro do campo.

## Desempenho

A colisão padrão em malhas grandes custa caro. Para peças que ninguém toca (cobertura, estrutura), considere `CanCollide = false`, `CanTouch = false` e `CollisionFidelity = Box`. Faça com autorização e meça antes e depois.
