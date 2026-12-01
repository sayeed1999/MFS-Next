package main

import (
	"fmt"
	"os"
)

// Skeleton only. T-02 adds the serve | migrate | seed subcommands, Echo, /health and /mcp.
func main() {
	cfg, err := loadConfig()
	if err != nil {
		fmt.Fprintln(os.Stderr, "config:", err)
		os.Exit(1)
	}
	log := newLogger(cfg.Server.LogLevel)
	log.Info("mfs skeleton loaded", "port", cfg.Server.Port, "seed_mode", cfg.Database.SeedMode)
}
