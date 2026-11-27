.PHONY: test test/operator test/package

test: test/operator test/package ## Run operator checks and the scientific package tests.

test/operator: ## Check menus and Make entrypoints using host Python; no Docker required.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m unittest discover -v -s tests/operator -p 'test_*.py'

test/package: ## Install and test the package offline in a disposable container.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.testing
