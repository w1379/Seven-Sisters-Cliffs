"""Optional Birling treatment for open, sun-facing chalk grassland.

All metre-space fields, survey samples and editable blend controls live in a
native shader group. Set Strength to zero for the previous pasture colour.
"""
from pathlib import Path
import sys
import bpy

ROOT = str(Path(__file__).resolve().parents[2])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from coast import group


MATERIAL = 'Chalk downland | grazed turf and sheep paths'
NAME = 'Birling | curing on the open chalk shoulders'


def _treatment():
    graph, inputs, outputs = group(NAME, [
        ('Existing turf', 'Color'), ('Position', 'Vector'), ('Surface normal', 'Vector'),
        ('July curing', 'Float'), ('Canopy closure', 'Float'), ('Inland', 'Float'),
        ('Path margin', 'Float'), ('Strength', 'Float')], [('Pasture', 'Color')])
    pos = inputs['Position']
    axis = graph.node('ShaderNodeSeparateXYZ', 'Coastline coordinates in metres')
    graph.put(axis.inputs[0], pos)
    x, y = axis.outputs['X'], axis.outputs['Y']
    west = graph.map(x, 2360, 2710, label='Fade in along the eastern Sisters')
    east = graph.map(x, 3500, 3830, 1, 0, 'Beyond Birling Gap')
    north = graph.map(y, 390, 700, 1, 0, 'Past the coastal pasture')
    lip = graph.map(inputs['Inland'], 4, 19, label='Keep the cliff rim')
    path = graph.map(inputs['Path margin'], 1.3, 5.6, label='Keep the chalk path')
    open_ground = graph.map(inputs['Canopy closure'], .035, .33, 1, 0, 'No foliage understorey')
    coverage = inputs['Strength']
    for factor in (west, east, north, lip, path, open_ground):
        coverage = graph.f('MULTIPLY', coverage, factor)

    # Facing the Channel promotes summer curing. Keep this influence broad and
    # subordinate to the existing survey rather than tracing individual facets.
    slope = graph.node('ShaderNodeVectorMath', 'Exposed south-west aspect')
    slope.operation = 'DOT_PRODUCT'
    graph.put(slope.inputs[0], inputs['Surface normal'])
    slope.inputs[1].default_value = (-.22, -.98, 0)
    exposure = graph.map(slope.outputs['Value'], -.14, .29, label='Channel-facing shoulder')
    survey = graph.map(inputs['July curing'], .105, .62, label='Measured July grass colour')
    habitat = graph.mix(.25, survey, exposure, 'Summer cover and slope exposure')

    # Two overlapping growth scales have irregular boundaries and no fixed
    # direction. A slow deformation varies the aspect ratio across the hillside.
    drift = graph.noise(pos, .013, 2.5, .51, 'Changes in local grazing direction', color=True)
    p = graph.vec('ADD', pos, graph.vec('SCALE', drift, 29), 'Gently meandering patch edges')
    broad = graph.noise(graph.vec('MULTIPLY', p, (.80, 1.11, .44)), .014, 2.15, .50,
                        'Broad changes in the summer sward')
    pockets = graph.noise(graph.vec('MULTIPLY', p, (1.12, .86, .65)), .038, 2.5, .49,
                          'Smaller sheltered pockets')
    patch = graph.mix(.27, broad, pockets, 'Heterogeneous grass regrowth')
    season = graph.mix(.29, patch, habitat, 'Patch boundaries follow field conditions')
    dry = graph.map(season, .34, .65, label='Green fescue to straw-tipped brome')
    # Multiplicative reflectance retains the existing mapped field boundaries.
    colour = graph.mix(dry, (.781, .962, 1.124, 1), (1.247, 1.078, .886, 1),
                       'Cool, fresh grass and sun-cured grass')
    adjusted = graph.vec('MULTIPLY', inputs['Existing turf'], colour, 'Relative albedo only')
    graph.put(outputs['Pasture'], graph.mix(coverage, inputs['Existing turf'], adjusted,
                                            'Colour in open eastern grassland'))
    graph.arrange()
    strength = graph.tree.interface.items_tree['Strength']
    strength.default_value = .90
    strength.min_value = 0
    strength.max_value = 1
    strength.description = 'Midsummer colour variation on the eastern chalk shoulders'
    return graph.tree


def apply(strength=.90):
    tree = bpy.data.materials[MATERIAL].node_tree
    existing = tree.nodes.get(NAME)
    if existing:
        existing.inputs['Strength'].default_value = strength
        return False

    def labelled(label):
        return next(node for node in tree.nodes if node.label == label)

    shelf = labelled('Understorey below the measured canopy')
    prior = shelf.inputs[1].links[0].from_socket
    split = labelled('Height, canopy closure and summer drying')
    geom = labelled('World position in metres')
    attrs = {node.attribute_name: node.outputs['Fac'] for node in tree.nodes if node.type == 'ATTRIBUTE'}
    outer = tree.nodes.new('ShaderNodeGroup')
    outer.node_tree = bpy.data.node_groups.get(NAME) or _treatment()
    outer.name = NAME
    outer.label = 'Summer colours of the open chalk meadow'
    outer.parent = shelf.parent
    outer.location = (shelf.location.x-80, shelf.location.y-365)
    outer.width = 265
    for socket, signal in (
            ('Existing turf', prior), ('Position', geom.outputs['Position']),
            ('Surface normal', geom.outputs['Normal']), ('July curing', split.outputs['Blue']),
            ('Canopy closure', split.outputs['Green']), ('Inland', attrs['inland']),
            ('Path margin', attrs['path_margin'])):
        tree.links.new(signal, outer.inputs[socket])
    outer.inputs['Strength'].default_value = strength
    tree.links.new(outer.outputs['Pasture'], shelf.inputs[1])
    return True
