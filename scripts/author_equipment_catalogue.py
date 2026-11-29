"""Seed editable sales and discovery locations without changing item bonuses."""


def author(project):
    prices = {item["id"]: item for item in project.content["economy"]}
    for recipe in project.content["gameplay"]["recipes"].values():
        recipe.setdefault(
            "sell_bronze",
            max(
                1,
                int(
                    sum(
                        prices.get(key, {}).get("buy", 1) * quantity
                        for key, quantity in recipe["cost"].items()
                    )
                    * 0.4
                ),
            ),
        )
        recipe.setdefault("discovery_maps", ["rosee"])
    project.validate()


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project("projects/authored")
    author(project)
    project.save()
    print("Prix de revente et lieux de découverte des équipements enregistrés.")
