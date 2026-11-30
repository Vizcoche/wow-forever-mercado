# Wiki — mercado de WoW Forever

Páginas generadas desde la base de datos. Cada afirmación lleva su procedencia.

## Etiquetas de procedencia

| Etiqueta | Significado |
|---|---|
| `Cliente` | Extraído del cliente del juego (build 1.60.1) |
| `Forever` | Visto en el servidor: escaneos de AH, jugadores, API |
| `≈Classic` | Estimación de Classic 1.12 (classic-db), no confirmado en Forever |
| `Hipótesis` | Tesis del análisis, pendiente de verificar |

## Specs


### Druida

- [Balance Druid](specs/balance-druid.md)
- [Feral Dps Druid](specs/feral-dps-druid.md)
- [Feral Tank Druid](specs/feral-tank-druid.md)
- [Restoration Druid](specs/restoration-druid.md)

### Cazador

- [Beast Mastery Hunter](specs/beast-mastery-hunter.md)
- [Marksmanship Hunter](specs/marksmanship-hunter.md)
- [Survival Hunter](specs/survival-hunter.md)
- [Survival Melee Hunter](specs/survival-melee-hunter.md)

### Mago

- [Arcane Mage](specs/arcane-mage.md)
- [Fire Mage](specs/fire-mage.md)
- [Frost Mage](specs/frost-mage.md)

### Paladín

- [Holy Paladin](specs/holy-paladin.md)
- [Protection Paladin](specs/protection-paladin.md)
- [Retribution Paladin](specs/retribution-paladin.md)
- [Shockadin Paladin](specs/shockadin-paladin.md)

### Sacerdote

- [Discipline Priest](specs/discipline-priest.md)
- [Holy Priest](specs/holy-priest.md)
- [Shadow Priest](specs/shadow-priest.md)

### Pícaro

- [Assassination Rogue](specs/assassination-rogue.md)
- [Combat Rogue](specs/combat-rogue.md)
- [Subtlety Rogue](specs/subtlety-rogue.md)

### Chamán

- [Elemental Shaman](specs/elemental-shaman.md)
- [Enhancement Shaman](specs/enhancement-shaman.md)
- [Restoration Shaman](specs/restoration-shaman.md)

### Brujo

- [Affliction Warlock](specs/affliction-warlock.md)
- [Demonology Warlock](specs/demonology-warlock.md)
- [Destruction Warlock](specs/destruction-warlock.md)

### Guerrero

- [Arms Warrior](specs/arms-warrior.md)
- [Fury Warrior](specs/fury-warrior.md)
- [Protection Warrior](specs/protection-warrior.md)

## Regenerar

```
python scripts/colector.py --casa EU-B111-Alliance
python scripts/ingesta.py --local
python scripts/bis.py
python scripts/wiki_gen.py
```
