# Only literal command-line selections reach the operator. Ambient values do not select resources.
unexport DOCKER_CONTEXT WHEELHOUSE NMR_INPUT_DOCKER_CONTEXT NMR_INPUT_WHEELHOUSE
ifeq ($(origin DOCKER_CONTEXT),command line)
override export NMR_INPUT_DOCKER_CONTEXT := $(value DOCKER_CONTEXT)
endif
ifeq ($(origin WHEELHOUSE),command line)
override export NMR_INPUT_WHEELHOUSE := $(value WHEELHOUSE)
endif

unexport OUTPUT NMR_INPUT_OUTPUT
ifeq ($(origin OUTPUT),command line)
override export NMR_INPUT_OUTPUT := $(value OUTPUT)
endif

unexport TAG NMR_INPUT_TAG
ifeq ($(origin TAG),command line)
override export NMR_INPUT_TAG := $(value TAG)
endif

unexport ARTIFACTS NMR_INPUT_ARTIFACTS
ifeq ($(origin ARTIFACTS),command line)
override export NMR_INPUT_ARTIFACTS := $(value ARTIFACTS)
endif

unexport FRONTEND_SOURCE NMR_INPUT_FRONTEND_SOURCE
ifeq ($(origin FRONTEND_SOURCE),command line)
override export NMR_INPUT_FRONTEND_SOURCE := $(value FRONTEND_SOURCE)
endif
