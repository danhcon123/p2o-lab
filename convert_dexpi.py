from pathlib import Path

from pydexpi.loaders import GraphAbstractor, GraphLoader, ProteusSerializer
from pydexpi.loaders.svg_loader import DrawDiagram

# -------------------------------------------------------------------
# Paths
# -------------------------------------------------------------------

# Path relative to dexpi_export.py
# xml_path = Path("tests/dexpi/C01V04-VER.EX01.xml")
<<<<<<< HEAD
xml_path = Path("tests/dexpi_1/AEM_DEXPI_full_visual_v5_integrated_physical_instrumentation.xml")

# SVG will be written here
output_path = Path("output/AEM_DEXPI_full_visual_v5_integrated_physical_instrumentation.svg")

if not xml_path.exists():
    raise FileNotFoundError(f"XML file not found: {xml_path.resolve()}")

# Create the output directory automatically
output_path.parent.mkdir(parents=True, exist_ok=True)

# -------------------------------------------------------------------
# Load DEXPI model from Proteus XML
# -------------------------------------------------------------------

model = ProteusSerializer().load(
    str(xml_path.parent),
    xml_path.name,
)

# -------------------------------------------------------------------
# Convert the DEXPI model into NetworkX graphs
# -------------------------------------------------------------------

graph_loader = GraphLoader()
plant_graph = graph_loader.parse_dexpi_to_graph(model)

process_graph = GraphAbstractor.build_process_graph(plant_graph)

print("Plant nodes:", plant_graph.number_of_nodes())
print("Plant edges:", plant_graph.number_of_edges())
print("Process nodes:", process_graph.number_of_nodes())
print("Process edges:", process_graph.number_of_edges())

# -------------------------------------------------------------------
# Export the graphical P&ID representation as SVG
# -------------------------------------------------------------------

if model.diagram is None:
    raise ValueError(
        "The DEXPI model does not contain a diagram. "
        "The SVG export requires graphical representation data in the XML file."
    )

drawer = DrawDiagram(
    model.diagram,
    padding=5.0,
    pretty=True,
)

drawer.save_svg(
    "AEM_DEXPI_proteus",
    str(output_path),
)

print(f"SVG exported successfully: {output_path.resolve()}")

# plant_graph.serialize("graph_output.ttl", format = "turtle")