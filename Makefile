override SHELL := /bin/bash
override .SHELLFLAGS := -eu -o pipefail -c
override .DEFAULT_GOAL := help
override REPOSITORY_ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))

include $(REPOSITORY_ROOT)/make/config.mk
include $(REPOSITORY_ROOT)/make/test.mk
include $(REPOSITORY_ROOT)/make/build.mk
include $(REPOSITORY_ROOT)/make/release.mk
include $(REPOSITORY_ROOT)/make/fixtures.mk

.PHONY: help
help: ## Show available commands without prompting or contacting Docker.
	@awk -F ':.*## ' '/^[a-z][a-z0-9_./-]*:.*## / { printf "  make %-24s %s\n", $$1, $$2 }' $(foreach path,$(MAKEFILE_LIST),"$(path)")
	@printf '\n%s\n' 'Container tests accept DOCKER_CONTEXT=<local rootless context> and WHEELHOUSE=<directory>.' 'Omitted choices prompt at a terminal; unattended runs require explicit values.'
