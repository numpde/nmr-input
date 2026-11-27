.PHONY: publish/prepare publish/release
publish/prepare: ## Qualify a clean committed release into OUTPUT; requires TAG=vX.Y.Z.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.release prepare

publish/release: ## Publish previously qualified ARTIFACTS through a verified GitHub draft.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.release publish
