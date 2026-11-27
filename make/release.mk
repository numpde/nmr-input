.PHONY: publish/prepare publish/release
publish/prepare: ## Qualify a clean committed release into tmp/release/<tag>/; prompts for TAG if omitted.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.release prepare

publish/release: ## Publish previously qualified ARTIFACTS through a verified GitHub draft.
	@cd "$(REPOSITORY_ROOT)" && python3 -B -m infrastructure.release publish
