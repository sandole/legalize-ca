.PHONY: all fetch convert build clean

all: fetch convert build

fetch:
	python3 scripts/fetch_xml.py

convert:
	python3 scripts/convert.py

build:
	python3 scripts/build_history.py

clean:
	rm -rf data/xml/ ca/
