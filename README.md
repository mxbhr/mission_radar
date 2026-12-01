# mission_radar

Veille automatique des missions freelance publiées sur Codeur.com, Free-Work et Koïno, avec alerte Telegram dès qu'une annonce correspond à votre profil.

Le bot tourne gratuitement sur GitHub Actions : aucun serveur à maintenir, aucune clé API payante.

## Fonctionnement

1. **Collecte** : toutes les heures en semaine, le bot lit les pages publiques d'annonces de chaque plateforme.
2. **Dédoublonnage** : les annonces déjà vues sont mémorisées dans `state/seen.json`, seules les nouvelles sont traitées.
3. **Filtrage** : chaque annonce reçoit un score selon des mots-clés pondérés (`n8n`, `python`, `IA`, `embarqué`…) ; les annonces hors cible (`wordpress`, `seo`, `cdi`…) sont écartées.
4. **Évaluation IA (optionnelle)** : les meilleures annonces sont notées sur 10 par un modèle via GitHub Models, qui rédige aussi une accroche pour répondre au client.
5. **Alerte** : un message Telegram par mission pertinente, avec budget, mots-clés et lien direct.

```
Codeur.com ─┐
Free-Work ──┼─► collecte ─► nouvelles ? ─► score mots-clés ─► note IA ─► Telegram
Koïno ──────┘
```

## Installation

1. Forker ou cloner ce dépôt.
2. Créer un bot Telegram avec [@BotFather](https://t.me/BotFather) (`/newbot`), puis lui envoyer `/start`.
3. Récupérer son identifiant Telegram auprès de [@userinfobot](https://t.me/userinfobot).
4. Dans **Settings → Secrets and variables → Actions**, ajouter :
   - `TELEGRAM_BOT_TOKEN` : le token donné par BotFather ;
   - `TELEGRAM_CHAT_ID` : votre identifiant.
5. Dans **Actions → radar**, cliquer sur **Run workflow** pour un premier passage.

Le premier passage indexe les annonces existantes sans les envoyer ; les suivants ne signalent que les nouveautés.

## Configuration

Tout se règle dans [`config.yaml`](config.yaml) :

- `sources` : pages à surveiller. Une source se définit par son URL et le motif des liens d'annonces, ce qui permet d'ajouter une plateforme sans écrire de code.
- `filter.include` / `filter.exclude` / `filter.min_score` : mots-clés et seuil.
- `ai.enabled` : active la note IA via GitHub Models (gratuit, quota limité) ; `ai.profile` décrit le profil recherché.
- `notify.max_per_run` : nombre maximal d'alertes par passage.

La fréquence se modifie dans [`.github/workflows/radar.yml`](.github/workflows/radar.yml) (expression cron, en heure UTC).

## Utilisation locale

```bash
pip install -r requirements.txt
python -m radar --dry-run          # affiche les alertes au lieu de les envoyer
python -m radar --dry-run --all    # ignore l'historique des annonces vues
python -m pytest                   # tests
```

## Limites

- Seules les pages publiques sont lues : les plateformes où les clients contactent le freelance (Malt) ne sont pas couvertes.
- Le bot signale les missions, il ne répond pas aux annonces : la candidature reste manuelle, conformément aux conditions d'utilisation des plateformes.
- Les horaires GitHub Actions peuvent être décalés de quelques minutes en période de forte charge.

## Licence

MIT
