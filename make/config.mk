# Only literal command-line selections reach the operator. Ambient values do not select resources.
unexport DOCKER_CONTEXT WHEELHOUSE NMR_INPUT_DOCKER_CONTEXT NMR_INPUT_WHEELHOUSE
ifeq ($(origin DOCKER_CONTEXT),command line)
override export NMR_INPUT_DOCKER_CONTEXT := $(value DOCKER_CONTEXT)
endif
ifeq ($(origin WHEELHOUSE),command line)
override export NMR_INPUT_WHEELHOUSE := $(value WHEELHOUSE)
endif
