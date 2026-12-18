<div align="center">

# Lume 3D

### Local AI Image-to-3D Studio

An open-source, self-hosted alternative for Meshy-style image-to-3D workflows. Generate meshes on your NVIDIA GPU, inspect them in an interactive 3D studio and export for Blender and 3D printing.

[Features](#features) · [Getting started](#getting-started) · [Português](#lume-3d--estúdio-local) · [Limitations](#limitations)

![Lume 3D studio showing an interactive generated mesh and Bambu A1 estimates](docs/images/lume-studio.png)

</div>

## Features

- **Image to 3D** with TripoSG and automatic background removal using U²-Net.
- **Interactive studio** with orbit, zoom, wireframe, history and a local job queue.
- **Mesh inspection** for watertightness, intersections, dimensions and sampled wall thickness.
- **Exports** to GLB, STL, 3MF and editable Blender files.
- **Bambu Lab A1 estimates** for PLA mass and print time, with optional automatic tree-support comparison.
- **Local processing** with no paid API required. Model weights must be downloaded during setup.

## Getting started

Windows, an NVIDIA CUDA GPU, Python 3.12 and Python 3.10 are required for the tested setup. Blender 4.5 and Bambu Studio enable editable exports and slicing estimates. The tested GPU is an RTX 3060 12 GB.

Clone the repository, follow the dependency and model setup notes below, then run **Abrir Lume 3D.cmd**. Open http://127.0.0.1:8764/ if the browser does not open automatically.

## Limitations

The current engine generates a single-color mesh from one image. Hidden geometry is estimated. Automatic multipart segmentation, texture generation, multi-view fusion and AMS filament mapping are not implemented. Slicer estimates require review before printing. The project is independent and has no affiliation with Meshy.

## Lume 3D — Estúdio local
# Lume 3D

Estúdio local instalado em `E:\Codex\Projetos\Lume3D` para esta estação Windows com RTX 3060 de 12 GB e 32 GB de RAM. Use **Abrir Lume 3D.cmd** para iniciar ou reabrir o estúdio em [127.0.0.1:8764](http://127.0.0.1:8764/). Mantenha o servidor ativo enquanto houver tarefas. Se ele já estiver aberto, o atalho reutiliza a instância. Encerre o servidor iniciado pelo atalho com Ctrl+C no console.

## Como gerar

1. Selecione **Usar exemplo** ou envie PNG, JPEG ou WebP de um só objeto. Prefira fundo liso, sem sombra forte. Um PNG recortado preserva melhor detalhes finos. Há limite de 24 MiB e 32 megapixels.
2. Escolha a altura em milímetros, a cor visual e a semente. A escala é definida por você. A imagem não fornece medidas reais. Para repetir a configuração, mantenha a mesma foto, semente e qualidade. O lado oculto é estimado.
3. Para receber também massa e tempo estimados, marque **Estimar na Bambu A1**. Essa etapa usa a CLI local com PLA Basic e camada de 0,20 mm, sem suporte. Quando a CLI aponta regiões flutuantes, o estúdio tenta também o cálculo com suportes automáticos em árvore para comparação. O cálculo sem suportes pode subestimar tempo e massa de objetos com balanços. Confira camadas, orientação e suportes no Bambu Studio. O estúdio não envia arquivos à impressora.
4. Clique em **Gerar modelo 3D**. O primeiro carregamento pode levar vários minutos. A fila usa uma tarefa por vez. Use **Histórico** para consultar, cancelar ou reabrir um resultado. Fechar a aba não cancela a tarefa.
5. Inspecione a malha, os avisos e a projeção lateral. Use **Exportar** para baixar o resultado, o bruto ou o relatório. Confira a imagem recortada se a silhueta ficou incompleta. Para corrigir o recorte, reenvie PNG com transparência.

| Modo | Passos TripoSG | Profundidade | Alvo de triângulos |
|---|---:|---:|---:|
| Rascunho | 15 | 8 | 90.000 |
| Padrão | 30 | 8 | 240.000 |
| Alta | 50 | 9 | 520.000 |

O alvo pode ser ultrapassado para preservar topologia. Alta aumenta o uso de memória. Se faltar VRAM, feche outros processos pesados ou escolha Padrão.

## Preparar um modelo existente

Envie um STL em Z vertical ou um GLB autônomo em Y vertical, de até 100 MiB e 2 milhões de triângulos. A altura é redefinida. A cena vira uma malha composta de cor única, sem animações ou texturas. Guarde o original quando precisar de materiais, partes independentes ou articulações. Essa rota ignora a IA, a remoção de ilhas e a redução de faces. A limpeza remove duplicatas e faces degeneradas e ajusta a orientação quando possível.

## O que fica salvo

Cada tarefa tem uma pasta própria em `jobs` com a entrada, os parâmetros, o registro de processamento e os resultados. Os arquivos permanecem no computador até a remoção pelo usuário. Para arquivar tarefas antigas, feche o servidor e copie ou mova as pastas desejadas para fora de `jobs`. O servidor recupera o histórico no próximo início. Uma tarefa interrompida por fechamento do servidor precisa ser reenviada.

- **model.glb** e **model.blend** guardam a geometria na escala em metros. O Blender exibe as unidades em milímetros.
- **model.stl** e **model.3mf** usam milímetros e Z vertical. O 3MF contém geometria e cor de exibição. Selecione impressora, material, posição e filamento no Bambu Studio. Não há mapeamento automático do AMS Lite.
- **report.json** registra dimensões, contagem de faces, componentes, arestas, normais, volume geométrico, possíveis autointerseções e amostragem de espessuras. O limiar de 0,8 mm serve como alerta para o bico de 0,4 mm. A busca por raios não cobre toda a peça. O volume geométrico também não indica o consumo de filamento.
- **bruto.glb** e **recorte.png** aparecem no fluxo de imagem. O bruto está nas coordenadas normalizadas do motor. Fragmentos muito pequenos podem ser removidos da versão tratada. Confira a versão original.
- Se solicitada e aprovada, a estimativa é registrada no relatório e em `slice/estimate.json`. O G-code temporário é evidência da simulação local. Refatie com suas configurações antes de fabricar.

A geração usa uma vista e produz uma superfície monocromática. Para produção multipartes, continuam necessários cortes, interfaces, encaixes, tolerâncias e testes físicos. O teste de volume de 256 mm verifica a caixa envolvente. Considere também brim, apoios e folgas do fatiador.

## Operação pelo terminal

Execute no diretório do projeto. O primeiro comando inicia a API. Os seguintes usam outra janela com o servidor aberto.

```powershell
.\.venv\Scripts\python.exe server.py
.\.venv\Scripts\python.exe lume.py sample.png --altura 120 --qualidade standard --semente 42 --estimar
.\.venv\Scripts\python.exe lume.py qa\block.stl --altura 20 --estimar
```

A API local oferece GET /api/health, GET e POST /api/jobs, GET /api/jobs/{id}, POST /api/jobs/{id}/cancel e GET /files/{id}/{nome}. Envie multipart com file, height, quality, seed, color e estimate. Não exponha a porta na rede. A API é de uso individual e não exige senha.

## Ambiente

O servidor usa Python 3.12 em .venv. A GPU usa o Python 3.10 local em python310 e .gpu, com Torch CUDA 12.4. Não mova a instalação sem reconstruir os ambientes virtuais. Os inventários estão em requirements.txt e requirements-gpu.txt. Os modelos, caches da aplicação e dependências ficam no E. O Windows, o Python 3.12 base, Blender 4.5, Bambu Studio e o driver NVIDIA são instalações existentes do sistema. Se o Blender mudar de lugar, defina LUME_BLENDER na sessão de inicialização.

Os pesos e o código do [TripoSG](https://github.com/VAST-AI-Research/TripoSG) vieram da instalação local do PalavraLume. O adaptador usa marching cubes do scikit-image. A versão local de inference_utils.py propaga os valores com sinal da grade anterior fora da faixa refinada. O arquivo de referência está em qa/inference_utils_original.py. O recorte usa [U²-Net](https://github.com/xuebinqin/U-2-Net) via ONNX Runtime e [pesos distribuídos pelo rembg](https://github.com/danielgatis/rembg/releases/tag/v0.0.0), MD5 60024c5c889badc19c04ad937298a77b. O exemplo corresponde a iuvbww.png do TripoSG. Three.js r170 está em vendor e addons. Consulte LICENSE e NOTICE dos fornecedores e os direitos das imagens antes de distribuir trabalhos ou o software.

## Testes

```powershell
$env:TEST_BAMBU='1'
.\.venv\Scripts\python.exe -m unittest -v test_geometry test_api
```

Os testes locais usam pastas temporárias e precisam das instalações de Blender e Bambu Studio desta máquina. Para verificar uma geração real, use o cliente com sample.png. Nenhum comando acima envia trabalho à impressora.



## Instalação a partir do GitHub

O repositório contém código e uma amostra de demonstração. Os pesos, ambientes Python e histórico são locais e ficam fora do Git. Para reproduzir a instalação, crie os ambientes Python 3.12 e 3.10, instale as dependências dos inventários correspondentes e obtenha os pesos de [VAST-AI/TripoSG](https://huggingface.co/VAST-AI/TripoSG) em engines/TripoSG/pretrained_weights/TripoSG. Baixe o [U²-Net](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx) em models/u2net.onnx. Consulte os requisitos de CUDA e as licenças dos fornecedores. O aplicativo utiliza Blender 4.5 e Bambu Studio instalados localmente.

