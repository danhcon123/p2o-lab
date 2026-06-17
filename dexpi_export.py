from pathlib import Path

from pydexpi.loaders import GraphAbstractor, GraphLoader, ProteusSerializer

# Path relative to dexpi_export.py
# xml_path = Path("tests/dexpi/C01V04-VER.EX01.xml")
xml_path = Path("tests/dexpi_1/ExampleSensingLocation.xml")
if not xml_path.exists():
    raise FileNotFoundError(f"XML file not found: {xml_path.resolve()}")

model = ProteusSerializer().load(
    str(xml_path.parent),
    xml_path.name,
)

graph_loader = GraphLoader()
plant_graph = graph_loader.parse_dexpi_to_graph(model)

process_graph = GraphAbstractor.build_process_graph(plant_graph)

print("Plant nodes:", plant_graph.number_of_nodes())
print("Plant edges:", plant_graph.number_of_edges())
print("Process nodes:", process_graph.number_of_nodes())
print("Process edges:", process_graph.number_of_edges())