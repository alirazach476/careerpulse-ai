"""Git clean filter: removes cell outputs from notebooks so published notebooks hold code only (outputs can show rows from licensed datasets).
Set up once: git config filter.nbstrip.clean "python scripts/strip_notebook_outputs.py" """
import json
import sys

nb = json.load(sys.stdin)
for cell in nb.get("cells", []):
    if cell.get("cell_type") == "code":
        cell["outputs"], cell["execution_count"] = [], None
sys.stdout.write(json.dumps(nb, indent=1, ensure_ascii=False) + "\n")
