from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET

from rdflib import Graph, Literal, Namespace, RDF, URIRef
from rdflib.namespace import XSD


# -------------------------------------------------------------------
# Project namespaces
# -------------------------------------------------------------------

PLANT = Namespace("https://example.org/aem/plant/")
SCHEMA = Namespace("https://example.org/aem/schema/")


# -------------------------------------------------------------------
# XML helpers
# -------------------------------------------------------------------

def local_name(tag: str) -> str:
    """
    Remove an XML namespace if one exists.

    Example:
        "{http://example.org}Equipment" -> "Equipment"
        "Equipment" -> "Equipment"
    """
    return tag.split("}", 1)[-1]


def direct_children(element: ET.Element, expected_name: str) -> list[ET.Element]:
    """
    Return direct child elements with a matching namespace-independent name.
    """
    return [
        child
        for child in list(element)
        if local_name(child.tag) == expected_name
    ]


def first_direct_child(element: ET.Element, expected_name: str) -> ET.Element | None:
    """
    Return the first direct child element with a matching namespace-independent name.
    """
    for child in list(element):
        if local_name(child.tag) == expected_name:
            return child
    return None


def get_location(element: ET.Element) -> tuple[str | None, str | None, str | None]:
    """
    Extract Position/Location X/Y/Z if available.
    """
    position = first_direct_child(element, "Position")
    if position is None:
        return None, None, None

    location = first_direct_child(position, "Location")
    if location is None:
        return None, None, None

    return location.get("X"), location.get("Y"), location.get("Z")


def normalize_predicate_name(text: str | None, fallback: str = "relatedTo") -> str:
    """
    Convert a relation label into a camelCase RDF predicate name.

    Example:
        "is located in" -> "isLocatedIn"
        "has logical start" -> "hasLogicalStart"
        "is the location of" -> "isTheLocationOf"
    """
    if not text:
        return fallback

    words = re.findall(r"[A-Za-z0-9]+", text.strip())
    if not words:
        return fallback

    return words[0].lower() + "".join(word[:1].upper() + word[1:] for word in words[1:])


def relation_predicate(relation_type: str | None) -> URIRef:
    """
    Convert a DEXPI association Type into a local RDF predicate URI.
    """
    return URIRef(SCHEMA[normalize_predicate_name(relation_type)])


def resource_uri(identifier: str) -> URIRef:
    """
    Create a stable RDF URI for a plant component or relation object.
    """
    safe_id = quote(identifier.strip(), safe="")
    return URIRef(PLANT[safe_id])


def class_uri(component_class: str) -> URIRef:
    """
    Create a local RDF class URI such as schema:Tank or schema:MeasuringLineFunction.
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


# -------------------------------------------------------------------
# ID indexing and validation
# -------------------------------------------------------------------

def build_id_index(root: ET.Element) -> dict[str, ET.Element]:
    """
    Build a dictionary from XML ID to element.
    """
    result: dict[str, ET.Element] = {}

    for element in root.iter():
        element_id = element.get("ID")
        if element_id:
            result[element_id] = element

    return result


def find_duplicate_ids(root: ET.Element) -> list[str]:
    """
    Return duplicate XML IDs.
    """
    ids = [element.get("ID") for element in root.iter() if element.get("ID")]
    return sorted([value for value, count in Counter(ids).items() if count > 1])


def validate_references(root: ET.Element, id_index: dict[str, ET.Element]) -> list[tuple[str, str, str]]:
    """
    Validate ItemID, FromID, and ToID references.

    Returns:
        List of tuples: (source_element_id_or_type, reference_attribute, missing_target_id)
    """
    missing: list[tuple[str, str, str]] = []

    for element in root.iter():
        source = element.get("ID") or local_name(element.tag)

        for attribute_name in ("ItemID", "FromID", "ToID"):
            target_id = element.get(attribute_name)
            if target_id and target_id not in id_index:
                missing.append((source, attribute_name, target_id))

    return missing


# -------------------------------------------------------------------
# RDF conversion helpers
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


def add_direct_xml_attributes(
    graph: Graph,
    component: ET.Element,
    component_node: URIRef,
) -> None:
    """
    Preserve important direct XML attributes as RDF literals.
    """
    for key, value in component.attrib.items():
        if value is None:
            continue

        # ID, ComponentClass, ComponentClassURI, ComponentName are already handled explicitly.
        if key in {"ID", "ComponentClass", "ComponentClassURI", "ComponentName"}:
            continue

        predicate = URIRef(SCHEMA[normalize_predicate_name(f"xml attribute {key}")])
        graph.add((component_node, predicate, Literal(value)))


def add_position_and_scale(
    graph: Graph,
    component: ET.Element,
    component_node: URIRef,
    component_id: str,
) -> None:
    """
    Export basic visual positioning data if available.
    """
    x, y, z = get_location(component)
    if x is not None:
        try:
            graph.add((component_node, SCHEMA.positionX, Literal(float(x), datatype=XSD.double)))
        except ValueError:
            graph.add((component_node, SCHEMA.positionX, Literal(x)))

    if y is not None:
        try:
            graph.add((component_node, SCHEMA.positionY, Literal(float(y), datatype=XSD.double)))
        except ValueError:
            graph.add((component_node, SCHEMA.positionY, Literal(y)))

    if z is not None:
        try:
            graph.add((component_node, SCHEMA.positionZ, Literal(float(z), datatype=XSD.double)))
        except ValueError:
            graph.add((component_node, SCHEMA.positionZ, Literal(z)))

    scale = first_direct_child(component, "Scale")
    if scale is not None:
        scale_x = scale.get("X")
        scale_y = scale.get("Y")

        if scale_x is not None:
            try:
                graph.add((component_node, SCHEMA.scaleX, Literal(float(scale_x), datatype=XSD.double)))
            except ValueError:
                graph.add((component_node, SCHEMA.scaleX, Literal(scale_x)))

        if scale_y is not None:
            try:
                graph.add((component_node, SCHEMA.scaleY, Literal(float(scale_y), datatype=XSD.double)))
            except ValueError:
                graph.add((component_node, SCHEMA.scaleY, Literal(scale_y)))


def add_association_node(
    graph: Graph,
    owner_node: URIRef,
    owner_id: str,
    association: ET.Element,
    association_index: int,
) -> None:
    """
    Convert a nested or global DEXPI Association into RDF.

    DEXPI-native nested association:
        <Association Type="is located in" ItemID="SensingNozzle_LSHH102A"/>

    Older/global association:
        <Association ID="ASSOC-..." Type="..." FromID="..." ToID="..."/>
    """
    relation_type = association.get("Type")
    predicate = relation_predicate(relation_type)

    association_id = association.get("ID") or f"{owner_id}/association/{association_index}"
    association_node = resource_uri(association_id)

    graph.add((association_node, RDF.type, SCHEMA.Association))
    graph.add((owner_node, SCHEMA.hasAssociation, association_node))

    if relation_type:
        graph.add((association_node, SCHEMA.associationType, Literal(relation_type)))
        graph.add((association_node, SCHEMA.relationPredicate, predicate))

    item_id = association.get("ItemID")
    from_id = association.get("FromID")
    to_id = association.get("ToID")

    # Native nested DEXPI association: source = owning component, target = ItemID
    if item_id:
        target_node = resource_uri(item_id)

        graph.add((association_node, SCHEMA.source, owner_node))
        graph.add((association_node, SCHEMA.target, target_node))
        graph.add((association_node, SCHEMA.itemID, target_node))

        graph.add((owner_node, predicate, target_node))
        graph.add((owner_node, SCHEMA.relatedTo, target_node))

    # Legacy/global association: source = FromID, target = ToID
    if from_id and to_id:
        from_node = resource_uri(from_id)
        to_node = resource_uri(to_id)

        graph.add((association_node, SCHEMA.source, from_node))
        graph.add((association_node, SCHEMA.target, to_node))
        graph.add((association_node, SCHEMA.fromID, from_node))
        graph.add((association_node, SCHEMA.toID, to_node))

        graph.add((from_node, predicate, to_node))
        graph.add((from_node, SCHEMA.relatedTo, to_node))


def add_connection_node(
    graph: Graph,
    owner_node: URIRef,
    owner_id: str,
    connection: ET.Element,
    connection_index: int,
) -> None:
    """
    Convert a DEXPI Connection into RDF.

    Example:
        <Connection FromID="SensingNozzle_LSHH102A" ToID="PIF_LSHH102A"/>
    """
    from_id = connection.get("FromID")
    to_id = connection.get("ToID")

    connection_id = connection.get("ID") or f"{owner_id}/connection/{connection_index}"

    # Make connection IDs stable and descriptive when FromID/ToID exist.
    if not connection.get("ID") and from_id and to_id:
        connection_id = f"{owner_id}/connection/{from_id}/to/{to_id}"

    connection_node = resource_uri(connection_id)

    graph.add((connection_node, RDF.type, SCHEMA.Connection))
    graph.add((owner_node, SCHEMA.hasConnection, connection_node))

    add_direct_xml_attributes(graph, connection, connection_node)

    if from_id:
        from_node = resource_uri(from_id)
        graph.add((connection_node, SCHEMA.fromID, from_node))
        graph.add((connection_node, SCHEMA.source, from_node))

    if to_id:
        to_node = resource_uri(to_id)
        graph.add((connection_node, SCHEMA.toID, to_node))
        graph.add((connection_node, SCHEMA.target, to_node))

    if from_id and to_id:
        from_node = resource_uri(from_id)
        to_node = resource_uri(to_id)

        # Direct relation useful for SPARQL.
        graph.add((from_node, SCHEMA.connectsTo, to_node))

        # Explicitly relate the InformationFlow / owner to both ends.
        graph.add((owner_node, SCHEMA.connectionFrom, from_node))
        graph.add((owner_node, SCHEMA.connectionTo, to_node))


def add_associations_and_connections(
    graph: Graph,
    component: ET.Element,
    component_node: URIRef,
    component_id: str,
) -> None:
    """
    Export direct-child Association and Connection elements.
    """
    for index, association in enumerate(direct_children(component, "Association"), start=1):
        add_association_node(
            graph=graph,
            owner_node=component_node,
            owner_id=component_id,
            association=association,
            association_index=index,
        )

    for index, connection in enumerate(direct_children(component, "Connection"), start=1):
        add_connection_node(
            graph=graph,
            owner_node=component_node,
            owner_id=component_id,
            connection=connection,
            connection_index=index,
        )


def add_component(graph: Graph, element: ET.Element) -> bool:
    """
    Convert an XML component into RDF.

    A component is any element with both:
        - ID
        - ComponentClass

    This captures:
        Equipment, Nozzle, PipingComponent, PipingNetworkSegment,
        ProcessInstrumentationFunction, InformationFlow,
        ProcessSignalGeneratingFunction, etc.
    """
    component_id = element.get("ID")
    component_class = element.get("ComponentClass")

    if not component_id or not component_class:
        return False

    component_node = resource_uri(component_id)
    xml_element_type = local_name(element.tag)

    graph.add((component_node, RDF.type, SCHEMA.DexpiComponent))
    graph.add((component_node, RDF.type, class_uri(component_class)))
    graph.add((component_node, SCHEMA.id, Literal(component_id)))
    graph.add((component_node, SCHEMA.componentClass, Literal(component_class)))
    graph.add((component_node, SCHEMA.xmlElementType, Literal(xml_element_type)))

    component_class_uri = element.get("ComponentClassURI")
    if component_class_uri:
        graph.add((component_node, SCHEMA.componentClassURI, URIRef(component_class_uri)))

    component_name = element.get("ComponentName")
    if component_name:
        graph.add((component_node, SCHEMA.componentName, Literal(component_name)))

    tag_name = element.get("TagName")
    if tag_name:
        graph.add((component_node, SCHEMA.tagName, Literal(tag_name)))

    add_direct_xml_attributes(graph, element, component_node)
    add_position_and_scale(graph, element, component_node, component_id)
    add_generic_attributes(graph, element, component_node, component_id)
    add_associations_and_connections(graph, element, component_node, component_id)

    return True


def add_plant_information(graph: Graph, root: ET.Element) -> None:
    """
    Export the PlantInformation block and its GenericAttributes.
    """
    plant_info = first_direct_child(root, "PlantInformation")
    if plant_info is None:
        return

    plant_node = resource_uri("PlantModel")
    info_node = resource_uri("PlantInformation")

    graph.add((plant_node, RDF.type, SCHEMA.PlantModel))
    graph.add((plant_node, SCHEMA.hasPlantInformation, info_node))
    graph.add((info_node, RDF.type, SCHEMA.PlantInformation))

    for key, value in plant_info.attrib.items():
        if value is None:
            continue
        predicate = URIRef(SCHEMA[normalize_predicate_name(key)])
        graph.add((info_node, predicate, Literal(value)))

    add_generic_attributes(
        graph=graph,
        component=plant_info,
        component_node=info_node,
        component_id="PlantInformation",
    )


# -------------------------------------------------------------------
# Recursive conversion with parent-child semantics
# -------------------------------------------------------------------

def is_component_element(element: ET.Element) -> bool:
    """
    Return True for DEXPI component-like elements.
    """
    return bool(element.get("ID") and element.get("ComponentClass"))


def walk_components(
    graph: Graph,
    element: ET.Element,
    parent_component_id: str | None = None,
) -> int:
    """
    Recursively convert components and preserve XML containment.

    This creates triples such as:
        plant:Tank-B001 schema:hasChild plant:Chamber_B001_Main .
        plant:Chamber_B001_Main schema:hasParent plant:Tank-B001 .
        plant:PIF_LSHH102A schema:hasChild plant:MLF_LSHH102A .
    """
    converted_count = 0

    current_parent_id = parent_component_id

    if is_component_element(element):
        component_id = element.get("ID")
        assert component_id is not None

        if add_component(graph, element):
            converted_count += 1

        component_node = resource_uri(component_id)

        if parent_component_id:
            parent_node = resource_uri(parent_component_id)

            graph.add((parent_node, SCHEMA.hasChild, component_node))
            graph.add((component_node, SCHEMA.hasParent, parent_node))
            graph.add((parent_node, SCHEMA.contains, component_node))
            graph.add((component_node, SCHEMA.containedIn, parent_node))

        current_parent_id = component_id

    for child in list(element):
        child_name = local_name(child.tag)

        # GenericAttributes are handled inside add_component.
        # Association and Connection are handled only when they are direct children
        # of the owning component, so we do not recursively treat them as components.
        if child_name in {"GenericAttributes", "GenericAttribute", "Association", "Connection"}:
            continue

        converted_count += walk_components(
            graph=graph,
            element=child,
            parent_component_id=current_parent_id,
        )

    return converted_count


# -------------------------------------------------------------------
# Main conversion
# -------------------------------------------------------------------

def convert_xml_to_rdf(xml_path: Path, output_path: Path, report_path: Path | None = None) -> Graph:
    """
    Convert a DEXPI-like Proteus XML file into an RDF Turtle file.

    Exported information:
        - Components and classes
        - GenericAttributes
        - PlantInformation
        - XML parent-child hierarchy
        - DEXPI-native nested Association ItemID relations
        - Legacy/global Association FromID/ToID relations
        - Connection FromID/ToID relations
        - Basic visual Position/Scale data
        - Reference validation report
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

    id_index = build_id_index(root)
    duplicate_ids = find_duplicate_ids(root)
    missing_references = validate_references(root, id_index)

    add_plant_information(graph, root)

    converted_count = walk_components(
        graph=graph,
        element=root,
        parent_component_id=None,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(destination=output_path, format="turtle")

    report_lines = [
        "# DEXPI to Turtle conversion report",
        "",
        f"Input XML: {xml_path}",
        f"Output TTL: {output_path}",
        f"Converted components: {converted_count}",
        f"Generated triples: {len(graph)}",
        f"XML IDs indexed: {len(id_index)}",
        f"Duplicate XML IDs: {len(duplicate_ids)}",
        f"Missing ItemID / FromID / ToID references: {len(missing_references)}",
        "",
    ]

    if duplicate_ids:
        report_lines.append("## Duplicate XML IDs")
        for duplicate_id in duplicate_ids:
            report_lines.append(f"- {duplicate_id}")
        report_lines.append("")

    if missing_references:
        report_lines.append("## Missing references")
        for source, attribute_name, target_id in missing_references:
            report_lines.append(f"- Source `{source}` has missing `{attribute_name}` target `{target_id}`")
        report_lines.append("")

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("\n".join(report_lines), encoding="utf-8")

    print(f"Converted components: {converted_count}")
    print(f"Generated triples:    {len(graph)}")
    print(f"XML IDs indexed:      {len(id_index)}")
    print(f"Duplicate XML IDs:    {len(duplicate_ids)}")
    print(f"Missing references:   {len(missing_references)}")
    print(f"Output file:          {output_path}")

    if report_path is not None:
        print(f"Report file:          {report_path}")

    return graph


# -------------------------------------------------------------------
# Command-line interface
# -------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert a DEXPI/Proteus XML file into an RDF Turtle file with physical hierarchy and instrumentation information-flow relations."
    )

    parser.add_argument(
        "xml_file",
        type=Path,
        help="Path to the input DEXPI/Proteus XML file.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("rdf/output/plant_model.ttl"),
        help="Path to the generated Turtle file.",
    )

    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="Optional path to a Markdown conversion report.",
    )

    args = parser.parse_args()

    convert_xml_to_rdf(
        xml_path=args.xml_file,
        output_path=args.output,
        report_path=args.report,
    )


if __name__ == "__main__":
    main()
