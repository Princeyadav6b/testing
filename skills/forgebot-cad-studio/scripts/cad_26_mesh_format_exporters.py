#!/usr/bin/env python3
"""Stage 2.6: Colored VRML 2.0 (.wrl), Multi-Part OBJ+MTL, and Solid STL Exporters."""
import os

def verify_mesh_outputs(paths):
    return {os.path.basename(p): (os.path.exists(p) and os.path.getsize(p) > 0) for p in paths}
