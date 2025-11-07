from enum import Enum

class CommentType(str, Enum):
  ITEM     = "ITEM"
  ORDER    = "ORDER"
  SKU      = "SKU"
  TRACKING = "TRACKING"
  SHIPMENT = "SHIPMENT"