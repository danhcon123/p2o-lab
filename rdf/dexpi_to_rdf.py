from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import quote

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.namespace import XSD
import xml.etree.ElementTree as ET


# -------------------------------------------------------------------
# Project namespaces
# -------------------------------------------------------------------

PLANT = Namespace("https://example.org/aem/plant/")
SCHEMA = Namespace("https://example.org/aem/schema/")


# -------------------------------------------------------------------
# Helper functions
# -------------------------------------------------------------------

def local_name(tag: str) -> str:
    """
    Remove an XML namespace if one exists.

    Example:
        "{http://example.org}Equipment" -> "Equipment"
        "Equipment" -> "Equipment"
    """
    return tag.split("}", 1)[-1]


def resource_uri(identifier: str) -> URIRef:
    """
    Create a stable RDF URI for a plant component.
    """
    safe_id = quote(identifier.strip(), safe="")
    return URIRef(PLANT[safe_id])


def class_uri(component_class: str) -> URIRef:
    """
    Create a local RDF class URI such as schema:Tank or schema:Pump.
    """
    safe_class = quote(component_class.strip(), safe="")
    return URIRef(SCHEMA[safe_class])


def parse_literal(value: str | None, value_format: str | None) -> Literal | None:
    """
    Convert XML string values into typed RDF literals where possible.
    """
    if value is None:
        return None

    text = value.strip()
    fmt = (value_format or "").strip().lower()

    try:
        if fmt in {"double", "float", "decimal"}:
            return Literal(float(text), datatype=XSD.double)

        if fmt in {"integer", "int", "long", "short"}:
            return Literal(int(text), datatype=XSD.integer)

        if fmt in {"boolean", "bool"}:
            return Literal(text.lower() in {"true", "1", "yes"}, datatype=XSD.boolean)

    except ValueError:
        # Keep malformed or unexpected values as strings instead of failing.
        pass

    return Literal(text)


def direct_children(element: ET.Element, expected_name: str) -> list[ET.Element]:
    """
    Return direct child elements with a matching namespace-independent name.
    """
    return [
        child
        for child in list(element)
        if local_name(child.tag) == expected_name
    ]


# -------------------------------------------------------------------
# XML-to-RDF conversion
# -------------------------------------------------------------------

def add_generic_attributes(
    graph: Graph,
    component: ET.Element,
    component_node: URIRef,
    component_id: str,
) -> None:
    """
    Convert GenericAttribute XML entries into RDF attribute nodes.
    """
    for generic_attributes in direct_children(component, "GenericAttributes"):
        attribute_set = generic_attributes.get("Set", "")

        for attribute in direct_children(generic_attributes, "GenericAttribute"):
            attribute_name = attribute.get("Name")

            if not attribute_name:
                continue

            attribute_node = resource_uri(
                f"{component_id}/attribute/{attribute_set}/{attribute_name}"
            )

            graph.add((component_node, SCHEMA.hasAttribute, attribute_node))
            graph.add((attribute_node, RDF.type, SCHEMA.DexpiAttribute))
            graph.add((attribute_node, SCHEMA.attributeName, Literal(attribute_name)))

            if attribute_set:
                graph.add((attribute_node, SCHEMA.attributeSet, Literal(attribute_set)))

            attribute_uri = attribute.get("AttributeURI")
            if attribute_uri:
                graph.add((attribute_node, SCHEMA.attributeURI, URIRef(attribute_uri)))

            value_format = attribute.get("Format")
            if value_format:
                graph.add((attribute_node, SCHEMA.valueFormat, Literal(value_format)))

            typed_value = parse_literal(attribute.get("Value"), value_format)
            if typed_value is not None:
                graph.add((attribute_node, SCHEMA.value, typed_value))

            unit = attribute.get("Units")
            if unit:
                graph.add((attribute_node, SCHEMA.unit, Literal(unit)))

            unit_uri = attribute.get("UnitsURI")
            if unit_uri:
                graph.add((attribute_node, SCHEMA.unitURI, URIRef(unit_uri)))


def add_component(graph: Graph, element: ET.Element) -> None:
    """
    Convert an XML component such as Equipment, PipingComponent,
    InstrumentationLoopFunction, or ProcessInstrument into RDF.
    """
    component_id = element.get("ID")
    component_class = element.get("ComponentClass")

    if not component_id or not component_class:
        return

    component_node = resource_uri(component_id)

    graph.add((component_node, RDF.type, class_uri(component_class)))
    graph.add((component_node, SCHEMA.id, Literal(component_id)))
    graph.add((component_node, SCHEMA.componentClass, Literal(component_class)))
    graph.add((component_node, SCHEMA.xmlElementType, Literal(local_name(element.tag))))

    component_class_uri = element.get("ComponentClassURI")
    if component_class_uri:
        graph.add(
            (
                component_node,
                SCHEMA.componentClassURI,
                URIRef(component_class_uri),
            )
        )

    tag_name = element.get("TagName")
    if tag_name:
        graph.add((component_node, SCHEMA.tagName, Literal(tag_name)))

    add_generic_attributes(
        graph=graph,
        component=element,
        component_node=component_node,
        component_id=component_id,
    )


def convert_xml_to_rdf(xml_path: Path, output_path: Path) -> Graph:
    """
    Convert DEXPI-like Proteus XML into a local RDF Turtle file.
    """
    if not xml_path.exists():
        raise FileNotFoundError(f"XML file not found: {xml_path}")

    tree = ET.parse(xml_path)
    root = tree.getroot()

    graph = Graph()

    graph.bind("plant", PLANT)
    graph.bind("schema", SCHEMA)
    graph.bind("rdf", RDF)
    graph.bind("xsd", XSD)

    supported_elements = {
        "Equipment",
        "PipingComponent",
        "ProcessInstrument",
        "InstrumentationLoopFunction",
        "ProcessSignalGeneratingFunction",
        "ProcessSignalGeneratingSystem",
        "ActuatingFunction",
        "PipingNetworkSegment",
    }

    converted_count = 0

    for element in root.iter():
        if local_name(element.tag) not in supported_elements:
            continue

        before = len(graph)
        add_component(graph, element)

        if len(graph) > before:
            converted_count += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(destination=output_path, format="turtle")

    print(f"Converted components: {converted_count}")
    print(f"Generated triples:    {len(graph)}")
    print(f"Output file:          {output_path}")

    return graph


# -------------------------------------------------------------------
# Command-line interface
# -------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert a DEXPI Proteus XML file into an RDF Turtle file."
    )

    parser.add_argument(
        "xml_file",
        type=Path,
        help="Path to the input Proteus XML file.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("rdf/output/plant_model.ttl"),
        help="Path to the generated Turtle file.",
    )

    args = parser.parse_args()

    convert_xml_to_rdf(
        xml_path=args.xml_file,
        output_path=args.output,
    )


if __name__ == "__main__":
    main()