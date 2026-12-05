.PHONY: fixtures/image fixtures/write
fixtures/image: ## Acquire pinned npm inputs through NETWORK_INTERFACE, then build the fixture environment offline.
	@$(provider_inputs); frontend=$$(choose FRONTEND_SOURCE); route=$$(choose_network_interface "$$NETWORK_INTERFACE_INPUT" "$$NETWORK_INTERFACE_INPUT_ORIGIN"); exec bash "$(REPOSITORY_ROOT)/make/fixtures.sh" image "$$NMR_SELECTED_DOCKER_ENDPOINT" "$$route" "$$frontend"

fixtures/write: ## Regenerate scientific specimens offline with the exact published fixture image.
	@$(provider_inputs); exec bash "$(REPOSITORY_ROOT)/make/fixtures.sh" write "$$NMR_SELECTED_DOCKER_ENDPOINT" none ''
