.PHONY: publish/prepare publish/release
publish/prepare: contracts/environment ## Qualify a clean committed TAG into a dated retained artifact run.
	@$(provider_inputs); pool=$$(choose WHEELHOUSE); tag=$$(choose TAG); exec bash "$(REPOSITORY_ROOT)/make/release.sh" prepare "$$NMR_SELECTED_DOCKER_ENDPOINT" "$$pool" "$$tag"

publish/release: ## Publish reviewed ARTIFACTS through a verified immutable GitHub draft.
	@source "$(provider_tools)/operator.sh" "$(REPOSITORY_ROOT)"; tag=$$(choose TAG); artifacts=$$(choose ARTIFACTS); export REPRO_TAG="$$tag"; exec bash "$(REPOSITORY_ROOT)/make/release.sh" publish '' '' "$$artifacts"
