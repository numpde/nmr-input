FROM node-base
WORKDIR /opt/frontend
# npm owns its lock/integrity checks in the explicit acquisition phase.
COPY --from=frontend / ./
USER node
ENTRYPOINT ["node"]
