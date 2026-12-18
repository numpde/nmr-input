override .DEFAULT_GOAL := help
override REPOSITORY_ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))

# hub.mk runs recipes in strict Bash under the verified SDK lease.
include $(REPOSITORY_ROOT)/hub/bootstrap/tools/hub.mk

override export REPRO_EXPLICIT_INPUTS += $(foreach name,TAG ARTIFACTS FRONTEND_SOURCE,$(if $(filter command line,$(origin $(name))),$(name)))
override export REPRO_TAG := $(value TAG)
override export REPRO_ARTIFACTS := $(value ARTIFACTS)
override export REPRO_FRONTEND_SOURCE := $(value FRONTEND_SOURCE)
unexport TAG ARTIFACTS FRONTEND_SOURCE

include $(REPOSITORY_ROOT)/make/release.mk
include $(REPOSITORY_ROOT)/make/fixtures.mk

.PHONY: help test/operator
help: ## Show shared commands and domain release/fixture recipes.
	@awk -F ':.*## ' '/^[a-z][a-z0-9_./-]*:.*## / { printf "  make %-24s %s\n", $$1, $$2 }' $(foreach path,$(MAKEFILE_LIST),"$(path)")

test/operator: ## Check the host publisher against a local Git remote and simulated GitHub.
	@exec bash "$(provider_tools)/test.sh" --host "$(REPOSITORY_ROOT)" operator_tests "$$REPRO_TEST_PATTERN" "$$REPRO_TEST_WORKERS"
