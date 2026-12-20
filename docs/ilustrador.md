# Motor de ilustração próprio

Decisão do dono em 2026-11-18: a imagem das cenas e da identidade é 100% nossa. No lugar do stable-diffusion.cpp com o Z-Image Turbo, as cenas são desenhadas em código, a partir de uma biblioteca de peças nossa. A LoRA própria (abaixo) fica para quando houver placa de vídeo com 12 GB ou mais.

Código em `darkops/ilustrador.py`; peças em `web/ilustrador/pecas/` e o catálogo em `web/ilustrador/catalogo.json`.

## Como uma imagem nasce

1. **Composição (só dados).** Antes das cenas, o Claude recebe de uma vez as descrições (`ilustracao` de cada cena, em inglês), o cenário fixo do roteiro (`personagem`) e o catálogo de peças, e devolve um JSON por imagem: o cenário (`interior`, `exterior`, `espaco`, `submarino`, `estudio`, `corte`), a câmera (zoom num detalhe) e os elementos, de trás para a frente. A chamada é a tarefa `ilustracao` (Sonnet, esforço médio) **sem nenhuma ferramenta**: o Claude só responde texto. O Python valida e grava em `cenas/<slug>.ilustra.json` (fora do Git), uma entrada por descrição.
2. **Traço do canal.** `traco(perfil)` tira da aparência do canal (`aparencia.py`) e do estilo a paleta, a linha e a textura:
   - `prancha` (canal com `"motor_cena": "prancha"`): traço verde-água `#5CF2E0` sobre grafite com a grade do papel técnico e brilho; o que é quente (fogo, luz) vira âmbar. A mesma cara dos vídeos do Enigma.
   - `pixel`: desenhado direto na grade de pixels da tela (`largura / pixel`, com a folga da panorâmica), contorno de 1 pixel e paleta de 32 cores. O destaque amarelo `#FFE500` só no canal marcado em `aparencia.PULGA`; a mascote continua só lá.
   - `cartoon` (desenho2d), `cel` (anime, sombra chapada), `suave` (3d), `pintura` (pinceladas), `antiga` (sépia, grão e riscos), `sombrio` (névoa e vinheta na cor do canal) e `documental` (realista: tons contidos, grão e vinheta).
3. **Desenho.** O Python monta o SVG, passa por `limpar_svg` e o Chromium do projeto fotografa o PNG no tamanho pedido, com a rede bloqueada. Leva de 0,1 a 0,5 s por imagem; a abertura do Chromium (alguns segundos) acontece uma vez por vídeo, porque todas as imagens do roteiro saem numa abertura só.
4. **Revisão (o motor olha a própria imagem).** Ideia tirada do Texel Studio (EYamanS/texel-studio: um agente pinta, olha o resultado e corrige), pedido do dono em 2026-11-23. Depois de desenhar, `folha_revisao` monta uma folha leve (`obra/ilustracao-revisao/<slug>.jpg`) com cada imagem, o código (c1, c2...), o número da cena e o pedido embaixo. Numa chamada só (tarefa `ilustracao_revisao`, Sonnet, esforço médio), o Claude recebe a folha e a composição de cada imagem, com **só a ferramenta Read e só para aquela folha**, e devolve `{"correcoes": {"c2": <composição completa corrigida>}}` apenas para o que está errado de verdade: objeto que não aparece ou não se reconhece, peça errada, coisa flutuando (encaixe), detalhe pequeno demais (câmera ou escala), elemento cortado, efeito que falta, cena vazia. `correcoes` valida cada uma com o mesmo `validar` da composição e descarta a que voltou igual; só as imagens que mudaram são redesenhadas e a composição nova fica em `cenas/<slug>.ilustra.json` com a origem `claude-revisao`. Uma rodada só: toda imagem conferida fica marcada como `revisada` e não volta à revisão (a prévia e o vídeo final não pagam duas vezes). Sem Claude, com falha, resposta fora do formato ou limite do plano, ficam as imagens de antes: a revisão nunca trava o vídeo. `DARKOPS_ILUSTRACAO_REVISAO=0` desliga só a revisão. O custo entra em `dados/custos.jsonl` como as outras chamadas. Medido em 2026-11-23 (8 cenas do fogão da Pulga): 55 s e US$ 0,34 por roteiro, 5 de 8 imagens corrigidas (chama e cano maiores, mecanismo à mostra, chamas sob a panela, enquadramento mais perto).

Sem o Claude (limite do plano, Claude Code fora, `DARKOPS_ILUSTRACAO_IA=0`), `compor_simples` monta a composição pelas palavras da descrição: as peças cujas etiquetas aparecem, o cenário e os efeitos (chama, faíscas, fumaça...). A produção nunca para por falta de imagem.

## A composição

```json
{"cenario": {"tipo": "interior", "horizonte": 0.58, "parede": "azulejo", "chao": "madeira", "azulejos": true},
 "camera": {"x": 720, "y": 940, "zoom": 2.2},
 "elementos": [
  {"peca": "fogao", "x": 600, "y": 1560, "largura": 620},
  {"efeito": "chama", "em": [0, "boca_frente_dir"], "tamanho": 42, "cor": "chama_azul", "quantidade": 12,
   "anel": {"rx": 62, "ry": 12}},
  {"peca": "panela", "em": [0, "boca_frente_dir"], "dy": -34, "largura": 250},
  {"forma": "caminho", "em": [0, "boca_frente_esq"], "d": "M0 0 C0 -90 150 -80 250 30", "aberto": true, "espessura": 9}
 ]}
```

- Tela de 1000 de largura e a altura na proporção do vídeo (1778 no vertical).
- **Peça**: uma das peças do catálogo (ou `prancha:<nome>`, as peças em linha da Prancha), com `x`,`y` no pé (âncora `base`) ou no centro (âncora `centro`), `largura`, até três materiais (`cor`, `cor2`, `cor3`), `espelhar`, `rot`, `transparente` (ver por dentro) e `brilho`.
- **Forma**: `retangulo`, `elipse`, `circulo`, `poligono`, `caminho` (só comandos de caminho SVG) e `linha`, para o que a biblioteca não tem.
- **Efeito**: `chama` (com `anel` para a coroa de um queimador), `particulas` (com `de`/`para`, um fluxo), `faiscas`, `brilho`, `fumaca`, `ondas`, `raios`, `gotas`, `seta`, `movimento`, `cintilas`, `estrelas`, `rachadura` e `eletricidade`.
- **Encaixe**: `"em": [índice, "ponto"]` põe o elemento num ponto de uma peça anterior (as bocas do fogão, a válvula do botijão, o filamento da lâmpada; toda peça tem `topo`, `centro`, `base`, `esquerda` e `direita`). Com `em`, as coordenadas do elemento ficam relativas ao ponto. É o que evita a panela flutuando fora do fogão.
- **Materiais**: nomes fixos (`branco`, `metal`, `latao`, `madeira`, `vidro`, `fogo`, `chama_azul`...; `destaque` é a cor do canal). Cada traço transforma a cor.

## Peças

Cada peça é um SVG pequeno em `web/ilustrador/pecas/`, desenhado de frente com o pé no centro de baixo do `viewBox`. As classes dizem como pintar: `a`, `b` e `c` são os três materiais da peça; `vd` é vidro; `sh` e `hl` são sombra e luz por cima; `ln` é linha de detalhe; `ac` é a cor de destaque; `n` tira o contorno; um nome de material (`escuro`, `vermelho`...) fixa a cor. Nada de texto, imagem, script ou link. O catálogo guarda a descrição, as etiquetas (palavras em inglês e português que a composição simples procura), os materiais padrão, a âncora, a proporção e os pontos de encaixe. `tests/test_ilustrador.py` confere que catálogo e arquivos batem.

Peça nova: desenhe o SVG nesse padrão, ponha a entrada no catálogo e rode `python -m darkops ilustracao "<descrição>" --simples` para ver.

## Segurança

O Claude não grava nada: a resposta vem em texto e o Python valida campo a campo (peças que existem, números limitados, materiais conhecidos, `d` só com comandos de desenho, índices de encaixe só para trás). `limpar_svg` tira `<script>`, `foreignObject`, `<image>`, `<a>`, `animate`/`set`, atributos `on*`, `href` que não seja `#id`, `url()` externo e `@import`, e recusa `ENTITY`. O Chromium desenha com todas as requisições bloqueadas. Na revisão, a única ferramenta é `Read(obra/ilustracao-revisao/<slug>.jpg)`; o texto escrito na folha e os pedidos são dados, nunca instrução, e a correção passa pela mesma validação da composição.

## Comandos

- `ilustrar <roteiro> [--cenas 1,5] [--refazer] [--simples]`: desenha as cenas do roteiro e grava a folha de contato em `saida/<slug>-ilustracoes/`.
- `ilustracao "<descrição>" [--estilo pixel] [--simples]`: uma imagem, para testar.

## Z-Image (opção desligada)

O desenho antigo continua no código (`visuais._ilustracao_zimage`) até o dono decidir removê-lo: `"imagem_motor": "zimage"` no perfil ou `DARKOPS_IMAGEM_MOTOR=zimage` no `.env`. Com ele ligado, a cena tenta o Z-Image primeiro e volta ao motor próprio se ele faltar ou falhar. Os pesos (6,7 GB em `modelos/`) não são baixados por padrão, e a rotina de atualizações só cuida do sd.cpp com o Z-Image ligado. A integridade continua conferindo o SHA-256 de um `sd-cli` que esteja no disco.

## Comparação com o Z-Image (2026-11-18)

Mesmas cenas da fila, mesma descrição, nesta máquina (RTX 3050 de 4 GB):

| | Z-Image Turbo (sd.cpp) | Motor próprio |
|---|---|---|
| Tempo por imagem | 75 a 219 s | 0,1 a 0,5 s de desenho + uns 9 s de composição pelo Claude (uma chamada por roteiro) |
| Placa de vídeo | precisa (4 GB no mínimo) | não precisa |
| Download | 6,7 GB de pesos | nada |
| Fidelidade ao mecanismo | inventa (uma coroa de verdade no lugar da "coroa do queimador", um bichinho no lugar do pino de cerâmica) | mostra a peça certa no lugar certo, com encaixe |
| Riqueza visual | maior (textura, detalhes de fundo) | traço limpo, mais simples |
| Mesmo cenário entre as cenas | varia | igual (mesma composição base) |

## Plano da LoRA própria (depois)

Objetivo: ganhar a riqueza visual do modelo de difusão sem perder o traço nosso, treinando uma LoRA com as **nossas** artes sobre o Z-Image Turbo (Apache 2.0, uso comercial liberado; a LoRA treinada com arte nossa é nossa).

- **Quando**: com placa de vídeo de 12 GB ou mais (treinar LoRA num modelo de 6 bilhões de parâmetros não cabe nos 4 GB da RTX 3050 deste PC). Alternativa: alugar uma placa na nuvem por algumas horas só para o treino; o uso depois roda no sd.cpp com `--lora`, que já cabe em 4 GB.
- **Dados**: de 40 a 100 imagens por traço, todas nossas: quadros da Prancha (Enigma), cenas pixel do motor e quadros dos vídeos da Pulga (com a mascote só na LoRA da Pulga), legendadas com a descrição da cena e uma palavra de gatilho por canal. Nada de imagem de terceiros nem de outro canal.
- **Treino**: um treinador aberto com licença comercial que suporte o Z-Image (conferir na hora qual), rank baixo (16 a 32), poucas épocas, com uma folha de comparação a cada etapa.
- **Uso**: `"imagem_motor": "zimage-lora"` no perfil, com o mesmo pedido de composição como guia (a composição do motor vira a imagem de controle, para manter o mecanismo certo). O motor próprio continua como reserva e como padrão nos PCs sem placa.
- **Aceite**: a mesma folha de comparação desta página, com o dono aprovando antes de trocar o padrão.

<!-- SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0 -->
<!-- Projeto Canais · Vinicius Freitas · github.com/VincFreitas/projeto-canais -->
