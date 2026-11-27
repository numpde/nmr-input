ARG NODE_IMAGE
FROM ${NODE_IMAGE}
WORKDIR /opt/frontend
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --omit=dev && npm cache clean --force
COPY src/spectrum/__tests__/data/4-chlorobenzylamine.jdx ./src/spectrum/__tests__/data/4-chlorobenzylamine.jdx
USER node
ENTRYPOINT ["node"]
