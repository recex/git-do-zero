.PHONY: test demo limpar

test:
	python3 -m unittest discover -s testes -t . -v

demo:
	@bash demo.sh

limpar:
	find . -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
	rm -rf build dist *.egg-info 2>/dev/null || true
