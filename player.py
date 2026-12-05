# keep track of the player's progress and discoveries
class Player:
    def __init__(self, username):
        self.username = username
        self.xp = 0
        self.level = 1

        # store unique animal ids
        self.discovered_species = set()

    # give player xp and check for level up
    def gain_xp(self, amount):
        self.xp += amount

        # allow multiple level ups if the player earns enough xp at once
        while self.xp >= 100:
            self.xp -= 100
            self.level += 1

    # award xp for spotting an animal
    def discover_animal(self, animal):
        # only award the new discovery bonus if this animal id has not been recorded before
        if animal.id not in self.discovered_species:
            self.discovered_species.add(animal.id)
            self.gain_xp(50)
            print(f"New discovery: {animal.name} (+50 XP)")
        else:
            self.gain_xp(10)
            print(f"Another {animal.name} spotted (+10 XP)")

    # give the player a title based on their current level
    def get_rank(self):
        if self.level >= 20:
            return "Master Explorer"
        elif self.level >= 15:
            return "Expert Naturalist"
        elif self.level >= 10:
            return "Wildlife Specialist"
        elif self.level >= 5:
            return "Experienced Naturalist"
        return "Beginner Explorer"

    # display player information
    def get_info(self):
        return f"{self.username} | Level: {self.level} | XP: {self.xp}/100"