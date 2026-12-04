## Artefacts: publish to our own storage

- To publish, share or "put up" a page, document, report or PDF, write it under `artefacts/` and use
  {%cmd artefacts%}. It is published from a commit to the user's own bucket, with every version kept.
  Never use the agent vendor's own publishing or sharing service for it{%if claude%} (Claude's Artifacts: the
  `mcp__claude-artifacts__*` publishing tools are denied){%endif%}.
- Guidance on how to draw or design a page is fine to use for an artefact{%if claude%}, e.g. `/artifact-diagramming`{%endif%}.
- Never rely on hosted artifact runtime capabilities{%if claude%} (`/artifact-capabilities`){%endif%}: the
  user's connectors, uploads, asking the model from the page, or data kept between visits. An artefact is
  a set of static files served from a bucket, and has none of them.
