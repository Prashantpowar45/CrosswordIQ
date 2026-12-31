test:
	python -m unittest discover -s tests -v

validate-sample:
	python check_puzzle.py data/sample_puzzle.json
