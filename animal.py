# store the basic details of a species in one object
class Animal:
  def __init__(self, id, name, scientific_name, rank):
    self.id = id 
    self.name = name
    self.scientific_name = scientific_name
    self.rank = rank
  
  # return the animal details as a single string
  def get_info(self):
    return f"{self.id}, {self.name}, {self.scientific_name}, {self.rank}"
  
