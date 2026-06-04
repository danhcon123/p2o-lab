# Skript to test the comos proteues export and the pydexpi proteues importer

from pydexpi.loaders import ProteusSerializer

directory_path = "tests/dexpi"
filename = "AEM_PID.xml"
my_loader = ProteusSerializer()
dexpi_model = my_loader.load(directory_path, filename)
i=1