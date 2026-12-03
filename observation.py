# represents a wildlife observation retrieved from the api
class Observation:
  def __init__(self, animal, observer, date, location, latitude, longitude, image_urls):
    self.animal = animal
    self.observer = observer
    self.date = date
    self.location = location
    self.latitude = latitude
    self.longitude = longitude
    self.image_urls = image_urls
    
  def get_info(self):
    return f" {self.animal.id}, {self.animal.name}, {self.observer}, {self.date}, {self.location}, {self.latitude}, {self.longitude}, {self.image_urls}"
  