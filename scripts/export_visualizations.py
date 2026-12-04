"""Extract the notebook's saved PNG plots without executing code."""
import argparse
import base64
import json
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path, default=Path("notebooks/capstone-eda.ipynb"))
    parser.add_argument("--output", type=Path, default=Path("visualizations/extracted"))
    args = parser.parse_args()
    notebook = json.loads(args.notebook.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    total = 0
    for i, cell in enumerate(notebook["cells"]):
        for j, output in enumerate(cell.get("outputs", [])):
            png = output.get("data", {}).get("image/png")
            if png:
                if isinstance(png, list):
                    png = "".join(png)
                path = args.output / f"cell_{i:03d}_{j:02d}.png"
                path.write_bytes(base64.b64decode(png))
                total += 1
    print(f"Extracted {total} saved PNG charts.")

if __name__ == "__main__":
    main()
