module Main (main) where

import Budget (defaultPartitions, headroomMb, isoCeilingMb, verifyBudget)
import Ipc (HarMessage (..), Subsystem (..), encodeFrame)
import System.Exit (exitFailure)

main :: IO ()
main = do
  putStrLn "[har_core] verifying Har OS reproducible ISO budget..."
  case verifyBudget defaultPartitions of
    Left err -> do
      putStrLn ("[har_core] ERROR: " ++ err)
      exitFailure
    Right used -> do
      putStrLn $
        "[har_core] OK: "
          ++ show used
          ++ " MB / "
          ++ show isoCeilingMb
          ++ " MB (slack: "
          ++ show (headroomMb defaultPartitions)
          ++ " MB)"
      let readyMsg = HarMessage MemD HarManager "BUDGET_VERIFIED" (show used ++ "MB")
      putStrLn $ "[har_core] ipc: " ++ encodeFrame readyMsg
