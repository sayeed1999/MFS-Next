package main

import (
	"fmt"
	"os"
	"strconv"
)

// DatabaseConfig is the SQLite ledger database.
type DatabaseConfig struct {
	URL      string // DATABASE_URL, e.g. file:/data/mfs.db
	SeedMode string // SEED_MODE: demo | reference | off
}

// ServerConfig is the HTTP server (health and /mcp).
type ServerConfig struct {
	Port     int    // PORT
	LogLevel string // LOG_LEVEL: debug | info | warn | error
}

// Config is the only place that reads env.
type Config struct {
	Database DatabaseConfig
	Server   ServerConfig
}

func loadConfig() (Config, error) {
	cfg := Config{
		Database: DatabaseConfig{
			URL:      os.Getenv("DATABASE_URL"),
			SeedMode: envOr("SEED_MODE", "demo"),
		},
		Server: ServerConfig{LogLevel: envOr("LOG_LEVEL", "info")},
	}
	if cfg.Database.URL == "" {
		return cfg, fmt.Errorf("DATABASE_URL is required")
	}
	switch cfg.Database.SeedMode {
	case "demo", "reference", "off":
	default:
		return cfg, fmt.Errorf("SEED_MODE must be demo, reference, or off")
	}
	port, err := strconv.Atoi(envOr("PORT", "8080"))
	if err != nil || port <= 0 {
		return cfg, fmt.Errorf("PORT must be a positive integer")
	}
	cfg.Server.Port = port
	return cfg, nil
}

func envOr(key, fallback string) string {
	if v, ok := os.LookupEnv(key); ok && v != "" {
		return v
	}
	return fallback
}
