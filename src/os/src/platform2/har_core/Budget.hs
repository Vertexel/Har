module Budget
  ( Partition (..)
  , isoCeilingMb
  , defaultPartitions
  , totalSizeMb
  , verifyBudget
  , headroomMb
  ) where

data Partition = Partition
  { partName :: String
  , partLayer :: String
  , partSizeMb :: Double
  } deriving (Show, Eq)

isoCeilingMb :: Double
isoCeilingMb = 200.0

defaultPartitions :: [Partition]
defaultPartitions =
  [ Partition "Linux 6.12 LTS Kernel"           "C"          18.2
  , Partition "Debian Bookworm Minimal Rootfs"  "Debian"     74.6
  , Partition "Har Manager (Native AOT)"        "C#"         24.8
  , Partition "Har Core IPC & Solver"           "Haskell"    16.4
  , Partition "Init, Compositor & Memory Daemon""C"          12.1
  , Partition "Har Shell (M3 UI & Typography)"  "JavaScript" 14.5
  , Partition "zram, KSM & CLI Diagnostics"     "C / Shell"  11.8
  , Partition "UEFI, GRUB & initramfs"          "Boot"       18.4
  , Partition "Firmware & TLS CA Store"         "Data"        7.6
  ]

totalSizeMb :: [Partition] -> Double
totalSizeMb = sum . map partSizeMb

verifyBudget :: [Partition] -> Either String Double
verifyBudget parts =
  let used = totalSizeMb parts
  in if used <= isoCeilingMb
       then Right used
       else Left ("ISO budget exceeded: " ++ show used ++ " MB > " ++ show isoCeilingMb ++ " MB")

headroomMb :: [Partition] -> Double
headroomMb parts = isoCeilingMb - totalSizeMb parts
