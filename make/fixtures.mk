.PHONY: fixtures/base-image/pull fixtures/image fixtures/write
fixtures/base-image/pull: ## Pull the pinned Node base into the selected engine.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.fixtures.run pull

fixtures/image: ## Build pinned JS dependencies; requires FRONTEND_SOURCE and DOCKER_CONTEXT; may use network.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.fixtures.run image

fixtures/write: ## Regenerate scientific specimens offline with the previously built fixture image.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.fixtures.run write
