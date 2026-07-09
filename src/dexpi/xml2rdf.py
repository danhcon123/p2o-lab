"""
xml2rdf.py

Copyright (c) 2026- Dresden University of Technology, Process-to-Order Group
Licensed under the MIT License. See LICENSE file in the project root for full license information.

This module converts the 'Konzepte' sheet of an Excel workbook to a Turtle (RDF) file.
Source references from the 'Quellen' sheet are added as dc:description annotations.

Contributors: Leon Urbas, Duc Nguyen
"""
from pydexpi.loaders import ProteusSerializer, GraphLoader, GraphAbstractor
from collections import Counter
import networkx as nx
from pyvis.network import Network
#import gravis as gv 
from rdflib import Graph, Namespace, Literal, URIRef
from rdflib.namespace import RDF, RDFS, OWL

import matplotlib.pyplot as plt
import argparse
from pathlib import Path
import sys

def load_dexpi_xml(directory: str, filename: str):
    path = Path(directory) / filename
    if not path.exists():
        sys.exit(f"Datei nicht gefunden: {path}")
    loader = ProteusSerializer()
    return loader.load(directory, filename)

"""
This checks whether an edge in the graph is a reference edge.
"""
def is_reference(data):
    return data.get("label") == "reference"  

"""
Capitalizes the first letter.
"""
def capFirst(text):
    if not text:
        return ''
    return text[0].upper() + text[1:]

"""Turn plural XML/DEXPI relation names into singular RDF predicates."""
def capFirstS(text):
    if not text:
        return ''
    if text[-1:] == 's':
       return text[0].upper() + text[1:-1]
    else:
       return text[0].upper() + text[1:]

"""Convert the pydexpi representation to a rdf graph following the data schema defined in dexpi 1.3.
The pydexpi internal scheme { "label": "Tank", "proteusId": "B001", tagName": "B001" } is converted to
tripples, e.g.
        ex:someNode rdf:type dexpi:Tank .
        ex:someNode rdfs:label "B001" .
        ex:someNode dexpi:tagName "B001" .

associations are converted to dexpi:has<Reference>, compositions (<Parts>) are converted to dexpi:has<Part>. 
"""
def rdf_graph(graph : Graph, build: str):
    rdf = Graph()

    EX = Namespace("http://example.org/")
    DEXPI = Namespace("http://www.dexpi.org#")
    rdf.bind("ex", EX)
    rdf.bind("rdfs", RDFS)
    rdf.bind("rdf", RDF)
    rdf.bind("dexpi", DEXPI)

    for node, attrs in graph.nodes(data=True):
        subj = node
        for key, value in attrs.items():
            if key == "proteusId": # "if proteusId", then "node rdfs:label value"
                rdf.add((URIRef(EX[subj]), RDFS.label, Literal(value)))
            elif key == "label": # if "label" then "node rdf:type dexpi:value"
                rdf.add((URIRef(EX[subj]), RDF.type, URIRef(DEXPI[value])))
            else: # orther wise, "node dexpi:key value"
                rdf.add((URIRef(EX[subj]), DEXPI[key], Literal(value)))

    """
    for every edge, create a relation from u to v .
    """
    for u, v, attrs in graph.edges(data=True):
        # Use the edge's "relation" attribute as the predicate, if present
        # If the edge is a reference edge, "predicate = has + attr_name", otherwise "predicate = has + singular(attr_name)"
        # e.g. : attr_name = "connections" -> dexpi:hasConnection
        if is_reference(attrs): 
            predicate = f"has{capFirst(attrs.get('attr_name', 'unknown'))}"
        else:
            predicate = f"has{capFirstS(attrs.get('attr_name', 'unknowns'))}"
        rdf.add((URIRef(EX[u]), URIRef(DEXPI[predicate]), URIRef(EX[v]))) # Then triple becomes ex:u dexpi:hasConnection ex:v .
    path = Path(build) / "pydexpi_graph.ttl"
    rdf.serialize(destination=path, format="turtle")
    print(f"serialized rdf graph to {path}")

"""
Interactive visualization using PyVis
"""
def show_graph(graph, dexpi_model, build : str):
    for n, data in graph.nodes(data=True):
        tooltip = "\n".join(f"{k}: {v}" for k, v in data.items())
        # This prints information about one specific tank/item.
        if data.get("tagName") == "T001":
            print(data)
            tank = dexpi_model.conceptualModel.taggedPlantItems[0]
            print(vars(tank))
#        tooltip = "<br>".join(f"<b>{k}</b>: {v}" for k, v in data.items())
        data["title"] = tooltip or str(n)          # hover text
        data["label"] = data.get("proteusId", str(n))  # short on-canvas label
    for u, v, data in graph.edges(data=True):
        data["title"] = "\n".join(f"{k}: {val}" for k, val in data.items())
#        data["title"] = "<br>".join(f"<b>{k}</b>: {val}" for k, val in data.items())

    # --- 2. Hand the NetworkX graph to PyVis ---
    net = Network(height="800px", width="100%", directed=True, notebook=False)
    net.from_nx(graph)
    # Optional: a UI panel to tweak physics/layout interactively
    net.show_buttons(filter_=["physics"])

    path = Path(build) / "pydexpi_graph.html"
    net.write_html(name=str(path))   # open this in a browser
    print(f"serialized multi graph to {path}")

#def display_graph(graph):
#   for n, data in graph.nodes(data=True):
#    data["hover"] = "\n".join(f"{k}: {v}" for k, v in data.items())  # newlines, not <br>
#
#    fig = gv.d3(graph, node_hover_neighborhood=True)
#    fig.display()           # or fig.export_html("pydexpi_graph.html") 

def visualize_graph(graph):
    plt.figure(figsize=(14, 10))

    # Choose a layout (spring is a good default for P&ID-style graphs)
    pos = nx.spring_layout(graph, k=0.5, iterations=50, seed=42)

    reference_edges = [(u, v) for u, v, d in graph.edges(data=True) if is_reference(d)]
    other_edges     = [(u, v) for u, v, d in graph.edges(data=True) if not is_reference(d)]

    labels = {
        n: data.get("dexpi_class", data.get("label", str(n)))
        for n, data in graph.nodes(data=True)
    }

    nx.draw_networkx_nodes(graph, pos, node_size=600, node_color="lightblue")
    nx.draw_networkx_labels(graph, pos, labels=labels, font_size=7)
    nx.draw_networkx_edges(graph, pos, edgelist=other_edges,
        edge_color="gray",style="solid",arrowstyle="->",width=1.5,node_size=600,
    )
    nx.draw_networkx_edges(graph, pos, edgelist=reference_edges,
        edge_color="crimson",style="dashed",arrowstyle="->",width=1.5,node_size=600,
    )

    plt.title("pyDEXPI P&ID Graph")
    plt.axis("off")
    plt.tight_layout()
    plt.show()

def tag(G, node_id) -> str:
    obj = G.nodes[node_id].get("dexpi_object")
    return str(getattr(obj, "TagName", node_id) if obj else node_id)

def parseargs():
    p = argparse.ArgumentParser()
    p.add_argument("filename", help="Dateiname")
    group = p.add_mutually_exclusive_group()
    group.add_argument("-p","--plot",action="store_true",help="Erzeuge statische Visualisierung")
    group.add_argument("-i","--interactive",action="store_true",help="Erzeuge interactive Visualisierung (html-datei)")
    p.add_argument("-s","--svg",action="store_true",help="Erzeuge SVG-Datei für Diagram")
    p.add_argument("-r","--rdf", action="store_true", help="Erzeuge RDF Datei (.ttl)")
    p.add_argument("-b","--build", default="build", help="Path for all the outputs")
 
    args = p.parse_args()
 
    return args

def main():
    args = parseargs()
    p = Path(args.filename)
    Path(args.build).mkdir(parents=True, exist_ok=True) # create build folder
    dexpi_model = load_dexpi_xml(str(p.parent), p.name)
    gl = GraphLoader()
    graph = gl.parse_dexpi_to_graph(dexpi_model)
    print("Plant nodes:", graph.number_of_nodes())
    print("Plant edges:", graph.number_of_edges())

#    process_graph = GraphAbstractor.build_process_graph(plant_graph)
#   print("Process nodes:", graph.number_of_nodes())
#   print("Process edges:", graph.number_of_edges())

    if args.interactive:
        show_graph(graph.copy(), dexpi_model, args.build)
    elif args.plot:
        visualize_graph(graph.copy())

    if args.rdf:
        rdf_graph(graph, args.build)


if __name__ == "__main__":
    main()
