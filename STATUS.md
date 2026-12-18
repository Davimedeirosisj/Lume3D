# Lume 3D • validação de 18/12/2026

Instalação em E:\Codex\Projetos\Lume3D. Aplicação e amostra locais. A entrega em E:\Codex\Entregas\Lume3D contém a amostra e evidências. O ZIP da amostra não é instalador. Os originais do PalavraLume e Meu Cantinho foram preservados.

## Decisões

- Usei TripoSG existente na estação com CUDA em Python 3.10 e copiei runtime e pesos para E. A aplicação usa FastAPI em Python 3.12, Three.js local, U²-Net em ONNX, Trimesh, PyMeshLab, Embree, Blender e Bambu Studio. A fila executa uma tarefa por vez e libera o processo de GPU depois da geração. As variáveis de cache e restrição de rede de modelos valem só para os processos do estúdio.
- O protótipo de extração anterior preenchia regiões não amostradas com valor de exterior. Na referência, isso criava uma segunda superfície e degraus. Agora a grade refinada herda o campo com sinal por interpolação trilinear e substitui a vizinhança da superfície pelos valores do decodificador. A validação é posterior à redução de faces. Os experimentos iniciais em qa são apenas diagnóstico.
- A fonte gerada fica disponível em bruto.glb. Para a geração, a limpeza remove fragmentos abaixo de 24 faces ou de 0,005% da soma dos volumes absolutos. Para GLB e STL importados não se faz esse descarte.
- O fatiamento de teste usa os perfis de sistema instalados da Bambu, materializados por tarefa, sem editar os perfis do usuário. A aplicação verifica o cabeçalho do G-code e só informa medidas para o perfil A1 confirmado. Se a CLI sinaliza regiões flutuantes em inglês, tenta a simulação adicional com árvore.

## Evidências

Uma imagem do conjunto de exemplos do TripoSG, iuvbww.png, processada como Guardiao.png. Modo Padrão, 30 passos, semente 42, altura 120 mm.

| Verificação | Resultado |
|---|---|
| Execução final na RTX 3060 | 218,02 s no motor, incluindo carga dos pesos. 295,09 s do início ao BLEND na primeira execução no E |
| Pico alocado pelo Torch | 4,263 GiB. Não representa toda a VRAM usada pelo sistema |
| Geometria | 418.092 faces brutas, 240.000 finais, uma superfície fechada, volume positivo |
| Checagens | 0 arestas abertas ou não manifold, 0 vértices não manifold e 0 faces com autointerseções detectadas |
| Dimensões | 96,19 × 76,25 × 120 mm, conferidas ao reabrir o 3MF e o BLEND |
| Parede | 2 de 4.096 raios abaixo de 0,8 mm. Mínimo amostral 0,1419 mm, requer revisão |
| Perfil | Bambu Lab A1 0,4 mm, PLA Basic, 0,20 mm, 15% de preenchimento, duas paredes |
| Sem suportes | 102,60 g e 3h09min55s. A CLI alertou sobre regiões sem apoio |
| Árvore automática | 113,22 g e 3h49min53s. Sem aviso equivalente na segunda simulação |

A comparação foi feita reimportando o GLB gerado a 120 mm. Os dados da geração estão em jobs/38ac25a166684a6282b03363590a84ea/report.json. Os resultados do fatiamento estão em jobs/1c6cedf20ba54f6baa6be4fcded0cfd2/slice/estimate.json. A massa e os tempos são estimativas do fatiador. Não houve impressão nem envio. A amostra não é uma peça comercial aprovada.

Os nove testes de test_api e test_geometry passaram. Consulte qa/tests_final.log. O navegador Chrome foi usado para importar GLB, solicitar estimativa e baixar 3MF. O SHA-256 do download coincidiu com o arquivo servido. A captura final está em output/playwright/estudio-final.png. O Blender 4.5.10 confirmou altura e faces em qa/blender_check.log. Os comandos de reprodução estão no README.md.

Limites desta validação incluem apenas uma referência real no modo Padrão. Rascunho e Alta são configuráveis e não foram avaliados na GPU nesta rodada. O motor usa uma imagem. A saída é monocromática, sem segmentação de peças, texturização, fusão de múltiplas vistas, encaixes ou atribuição automática ao AMS. Não houve teste com a conexão de rede fisicamente desconectada.

