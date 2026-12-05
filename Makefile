override SHELL := /bin/bash
override .SHELLFLAGS := -eu -o pipefail -c
override .DEFAULT_GOAL := help
override REPOSITORY_ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))

include $(REPOSITORY_ROOT)/make/bootstrap/acquisition/tools/provider.mk

# Release choices are literal operator inputs, just like shared package choices.
override export REPRO_EXPLICIT_INPUTS += $(foreach name,TAG ARTIFACTS FRONTEND_SOURCE,$(if $(filter command line,$(origin $(name))),$(name)))
override export REPRO_TAG := $(value TAG)
override export REPRO_ARTIFACTS := $(value ARTIFACTS)
override export REPRO_FRONTEND_SOURCE := $(value FRONTEND_SOURCE)
unexport TAG ARTIFACTS FRONTEND_SOURCE

include $(REPOSITORY_ROOT)/make/release.mk
include $(REPOSITORY_ROOT)/make/fixtures.mk

.PHONY: help test/package test/operator package/build contracts/environment
help: ## Show shared commands and domain release/fixture recipes.
	@awk -F ':.*## ' '/^[a-z][a-z0-9_./-]*:.*## / { printf "  make %-24s %s\n", $$1, $$2 }' $(foreach path,$(MAKEFILE_LIST),"$(path)")

package/build: contracts/environment ## Build and qualify wheel + sdist offline into a dated retained run.
	@$(provider_inputs); pool=$$(choose WHEELHOUSE); exec bash "$(REPOSITORY_ROOT)/make/release.sh" build "$$NMR_SELECTED_DOCKER_ENDPOINT" "$$pool" ''

test/package: package/build ## Qualify installed wheel, source rebuild and scientific package tests.

test/operator: ## Run nmr-input release policy tests through the common offline suite owner.
	@$(provider_inputs); pool=$$(choose WHEELHOUSE); export REPRO_WHEELHOUSE="$$pool"; exec bash "$(provider_tools)/test.sh" "$(REPOSITORY_ROOT)" "$$NMR_SELECTED_DOCKER_ENDPOINT" contracts operator 'test_*.py' 1

contracts/environment: ## Materialize the separately locked lightweight contract environment offline.
	@$(provider_inputs); pool=$$(choose WHEELHOUSE); exec bash "$(provider_tools)/image_build.sh" "$(REPOSITORY_ROOT)" "$$NMR_SELECTED_DOCKER_ENDPOINT" contracts "$$pool"
