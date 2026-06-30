# Skript to test the comos proteues export and the pydexpi proteues importer

from pydexpi.loaders import ProteusSerializer

directory_path = "tests/dexpi"
filename = "C01V04-VER.EX01.xml"
my_loader = ProteusSerializer()
dexpi_model = my_loader.load(directory_path, filename)
i=1