module Ipc
  ( Subsystem (..)
  , HarMessage (..)
  , encodeFrame
  ) where

data Subsystem
  = InitD
  | MemD
  | Compositor
  | HarManager
  | HarShell
  deriving (Show, Eq)

data HarMessage = HarMessage
  { msgSource  :: Subsystem
  , msgTarget  :: Subsystem
  , msgCommand :: String
  , msgPayload :: String
  } deriving (Show, Eq)

encodeFrame :: HarMessage -> String
encodeFrame msg =
  "HAR/1 " ++ show (msgSource msg)
           ++ " -> " ++ show (msgTarget msg)
           ++ " [" ++ msgCommand msg ++ "] "
           ++ msgPayload msg
