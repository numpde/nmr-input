.PHONY: package/build
package/build: ## Build and qualify wheel + source archive offline; requires an empty OUTPUT directory.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.release build
