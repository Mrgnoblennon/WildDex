# represents an animal species
class Animal:
  def __init__(self, id, name, scientific_name, rank):
    self.id = id 
    self.name = name
    self.scientific_name = scientific_name
    self.rank = rank
  
  def get_info(self):
    return f"{self.id}, {self.name}, {self.scientific_name}, {self.rank}"
  
