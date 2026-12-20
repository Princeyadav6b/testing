#!/usr/bin/env python3
"""Stage 2.7: Multi-Layer 2D AutoCAD/Creo DXF Orthographic Projection Helper."""

DXF_LAYERS = ["TOP", "SIDE", "FRONT", "DIM", "TITLE"]

def get_dxf_layer_spec():
    return list(DXF_LAYERS)
