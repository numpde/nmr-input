.PHONY: fixtures/image fixtures/write
fixtures/image: ## Acquire pinned npm inputs through NETWORK_INTERFACE, then build the fixture environment offline.
	@$(provider_inputs); frontend=$$(choose FRONTEND_SOURCE); route=$$(choose_network_interface "$$NETWORK_INTERFACE_INPUT" "$$NETWORK_INTERFACE_INPUT_ORIGIN"); exec bash "$(REPOSITORY_ROOT)/make/fixtures.sh" image "$$NMR_SELECTED_DOCKER_ENDPOINT" "$$route" "$$frontend"

fixtures/write: ## Regenerate scientific specimens offline with the exact published fixture image.
	@$(provider_inputs); exec bash "$(REPOSITORY_ROOT)/make/fixtures.sh" write "$$NMR_SELECTED_DOCKER_ENDPOINT" none ''

.PHONY: fixtures/base-image/pull
fixtures/base-image/pull: ## Acquire the declared maintainer bases and resolver into the selected engine through NETWORK_INTERFACE.
	@$(provider_inputs); route=$$(choose_network_interface "$$NETWORK_INTERFACE_INPUT" "$$NETWORK_INTERFACE_INPUT_ORIGIN"); \
	images=$$(env -u COMPOSE_FILE -u COMPOSE_PROFILES -u COMPOSE_ENV_FILES docker --host "$$NMR_SELECTED_DOCKER_ENDPOINT" compose --env-file /dev/null --project-directory "$(REPOSITORY_ROOT)" -f "$(REPOSITORY_ROOT)/compose/images.yaml" config --no-path-resolution --format json | python3 -I -S -B "$(provider_tools)/image_build.py" image-sources); \
	mapfile -t references <<< "$$images"; exec bash "$(provider_tools)/acquire.sh" --images "$(REPOSITORY_ROOT)" "$$NMR_SELECTED_DOCKER_ENDPOINT" "$$route" "$${references[@]}"
