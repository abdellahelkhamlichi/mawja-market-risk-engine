# MAWJA

**[Page interactive](https://abdellahelkhamlichi.github.io/mawja-market-risk-engine/)** · [English](README.md) · [Résultats](docs/results.md) · [Protocole](docs/protocol.md) · [Suivi en direct](live/README.md)

Chaque soir, MAWJA dit combien un portefeuille peut perdre demain. Puis il compte combien de fois il s'est trompé, et publie le compte.

*Mawja*, c'est la vague. Une limite de perte est une digue : trop basse, les vagues passent ; trop haute, l'argent qu'elle immobilise ne sert à rien d'autre. La plupart des
rapports de risque montrent la digue. Celui-ci montre ce qui est passé par-dessus.

<!-- results -->
| | Prévu | Courbe en cloche | 500 jours rejoués | **MAWJA** |
|---|---|---|---|---|
| Portefeuille mondial, jours au-delà de la limite | 34 | 65 | 41 | **33** |
| Bourse de Casablanca (MASI), jours au-delà | 52 | 101 | 71 | **57** |
| 30 indices mondiaux où le compte est bon |  | 0 | 12 | **27** |
| Risque d'un second dépassement le lendemain | 1 % | 5 % | 11 % | **1 %** |
<!-- /results -->

La limite est la VaR à 99 % : un jour sur cent devrait la dépasser. La méthode a été choisie sur les années avant 2013, puis figée dans Git. Les années 2013 à 2026,
Casablanca et les autres marchés n'ont été ouverts qu'une fois. **Cinq attentes sur quatorze n'ont pas tenu ; [chacune est expliquée](docs/results.md).**

Ce qui en ressort :

- **Un bon compte peut cacher une mauvaise prévision.** Sur huit actions de Casablanca, le nombre de dépassements était parfait, 35 pour 34 attendus, et la limite était presque
  deux fois trop haute. Une action restée immobile des mois avait cassé le modèle. Il a été corrigé, puis testé de nouveau sur des portefeuilles jamais ouverts.
- **Un an de backtest prouve peu.** Une limite 10 % trop basse est repérée une fois sur dix après un an, huit fois sur dix après treize ans.
- **Un portefeuille optimisé pour perdre peu a l'air plus sûr qu'il ne l'est.** Il a dépassé sa propre limite 56 fois au lieu de 34.
- **Le ton des journaux n'ajoute rien** aux prix et au VIX pour prévoir la volatilité du lendemain.

## Essayer

```bash
pip install -e .
mawja tonight                                              # un marché inventé, sans téléchargement
mawja tonight cours.csv --weights "ATW=0.5,IAM=0.5" --value 200000 --note note.pdf --language fr
mawja serve                                                # API sur http://localhost:8000/docs
```

`cours.csv` contient les dates dans la première colonne, puis une colonne de cours par position ; 251 jours au moins, 1 000 si possible. Deux exemples de la note d'une page :
[portefeuille mondial](docs/examples/note_en.pdf), [Casablanca, en français](docs/examples/note_fr.pdf). Ou `docker compose up`, puis http://localhost:8080 pour la page.

Les routes de l'API, le schéma et les étapes pour tout refaire sont dans le [README anglais](README.md).

## Limites

- Un jour à l'avance, positions gardées, pas d'options, pas de vente à découvert, pas de coût de liquidité.
- La limite est trop basse pour les actions rarement échangées : 1,4 % des jours au-delà au lieu de 1 %. Le programme le signale quand il en voit une.
- Après un très mauvais jour, un second est un peu plus fréquent que prévu sur les portefeuilles américains. Ce n'est pas le cas sur les 30 indices mondiaux.
- Dans la plus grande crise du test, février et mars 2020, le meilleur test de résistance restait trop bas : 13,5 % annoncés, 18,1 % perdus.
- Les cours viennent de copies publiques, figées ici ; ceux de Casablanca ne sont pas corrigés des dividendes.
- C'est une mesure de risque, pas un conseil d'achat ou de vente.

Abdellah El Khamlichi
