# sighting class for user observations
class Sighting:
  def __init__(self, sighting_id,  animal, image, date, latitude, longitude, notes="", location=""):
    self.sighting_id = sighting_id
    # keep the animal object alongside the details of the user's own sighting
    self.animal = animal
    self.image = image
    self.date = date
    self.latitude = latitude
    self.longitude = longitude
    self.notes = notes
    # store the location entered by the player instead of requiring coordinates
    self.location = location
  
  # return the saved sighting details in a readable format
  def get_info(self):
    return f"{self.sighting_id}, {self.animal.name}, {self.image}, {self.date}, {self.latitude}, {self.longitude}, {self.notes}" 