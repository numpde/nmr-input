.PHONY: contracts/environment package/build test/package publish/prepare publish/release
override qualification_inputs := $(provider_inputs); pool=$$(choose WHEELHOUSE)
override build_contracts := bash "$(provider_tools)/image_build.sh" "$(REPOSITORY_ROOT)" "$$NMR_SELECTED_DOCKER_ENDPOINT" contracts "$$pool"

contracts/environment: ## Build only the lightweight contract environment offline.
	@$(qualification_inputs); exec $(build_contracts)

test/package: package/build ## Run the same offline qualification as package/build.
package/build: ## Build and qualify the wheel and source archive offline.
	@$(qualification_inputs); $(build_contracts); \
	exec bash "$(REPOSITORY_ROOT)/make/release.sh" build "$$NMR_SELECTED_DOCKER_ENDPOINT" "$$pool" ''

publish/prepare: ## Qualify a clean committed TAG into a dated retained artifact run.
	@$(qualification_inputs); tag=$$(choose TAG); $(build_contracts); \
	exec bash "$(REPOSITORY_ROOT)/make/release.sh" prepare "$$NMR_SELECTED_DOCKER_ENDPOINT" "$$pool" "$$tag"

publish/release: ## Publish reviewed ARTIFACTS through a verified immutable GitHub draft.
	@source "$(provider_tools)/operator.sh" "$(REPOSITORY_ROOT)"; tag=$$(choose TAG); artifacts=$$(choose ARTIFACTS); export REPRO_TAG="$$tag"; exec bash "$(REPOSITORY_ROOT)/make/release.sh" publish '' '' "$$artifacts"
