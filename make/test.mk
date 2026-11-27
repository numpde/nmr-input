.PHONY: test test/operator test/package

test: test/operator test/package test/python313 ## Run operator checks and the scientific package tests.

test/operator: ## Check menus and Make entrypoints using host Python; no Docker required.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m unittest discover -v -s tests/operator -p 'test_*.py'

test/package: ## Install and test the package offline in a disposable container.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.testing

.PHONY: test/python313
test/python313: ## Qualify the package against MolDeTr's Python 3.13 scientific environment.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.testing 313
