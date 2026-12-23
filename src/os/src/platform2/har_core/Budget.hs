module Budget
  ( Partition (..)
  , isoCeilingMb
  , liteCeilingMb
  , defaultPartitions
  , litePartitions
  , totalSizeMb
  , verifyBudget
  , verifyBudgetWith
  , headroomMb
  ) where

data Partition = Partition
  { partName   :: String
  , partLayer  :: String
  , partSizeMb :: Double
  } deriving (Show, Eq)

isoCeilingMb :: Double
isoCeilingMb = 200.0

liteCeilingMb :: Double
liteCeilingMb = 160.0

defaultPartitions :: [Partition]
defaultPartitions =
  [ Partition "Linux 6.12 LTS Kernel"            "C"          18.2
  , Partition "Debian Bookworm Minimal Rootfs"   "Debian"     74.6
  , Partition "Har Manager (Native AOT)"         "C#"         24.8
  , Partition "Har Core IPC & Budget Verifier"   "Haskell"    16.4
  , Partition "Init, Compositor & Memory Daemon" "C"          12.1
  , Partition "Har Shell (M3 UI & Typography)"   "JavaScript" 14.5
  , Partition "zram, KSM & CLI Diagnostics"      "C / Shell"  11.8
  , Partition "UEFI, GRUB & initramfs"           "Boot"       18.4
  , Partition "Firmware & TLS CA Store"          "Data"        7.6
  ]

-- Har Lite (1,024 MB minimum RAM) — exact sum: 148.6 MB <= 160.0 MB
litePartitions :: [Partition]
litePartitions =
  [ Partition "Linux 6.12 LTS Kernel (Lite)"     "C"          16.4
  , Partition "Debian Bookworm Minimal Rootfs"   "Debian"     62.8
  , Partition "Har Manager Lite (Trimmed CLI)"   "C#"         14.2
  , Partition "Har Core IPC & Verifier"          "Haskell"    11.4
  , Partition "Init, Compositor Lite & zram"     "C"           9.2
  , Partition "Har Shell Lite (M3 Essentials)"   "JavaScript" 10.6
  , Partition "Essential CLI & Diagnostics"      "C / Shell"   5.8
  , Partition "UEFI / BIOS Boot & initramfs"     "Boot"       12.6
  , Partition "Core Firmware & TLS CA Store"     "Data"        5.6
  ]

totalSizeMb :: [Partition] -> Double
totalSizeMb = sum . map partSizeMb

verifyBudgetWith :: Double -> [Partition] -> Either String Double
verifyBudgetWith ceiling parts =
  let used = totalSizeMb parts
  in if used <= ceiling
       then Right used
       else Left ("ISO budget exceeded: " ++ show used ++ " MB > " ++ show ceiling ++ " MB")

verifyBudget :: [Partition] -> Either String Double
verifyBudget = verifyBudgetWith isoCeilingMb

headroomMb :: [Partition] -> Double
headroomMb parts = isoCeilingMb - totalSizeMb parts
