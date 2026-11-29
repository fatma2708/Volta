"""Un module par onglet du dashboard. Chacun expose `render(ctx)`, qui dessine l'onglet à partir du
contexte calculé une seule fois dans metrics.build_context (aucun calcul lourd dans les onglets)."""
