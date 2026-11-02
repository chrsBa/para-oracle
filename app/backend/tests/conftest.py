import os

# Tests never call Claude: use Pydantic AI's TestModel. Set before para_oracle.main is imported.
os.environ["PARA_MODEL"] = "test"
