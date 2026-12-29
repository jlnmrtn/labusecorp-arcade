#---------------------------------------------------------------------------------
# The Secret of Velvet Cove — Nintendo Switch 1 (libnx + switch-sdl2) Makefile
#---------------------------------------------------------------------------------
.SUFFIXES:

ifeq ($(strip $(DEVKITPRO)),)
$(error "Please set DEVKITPRO in your environment. export DEVKITPRO=/opt/devkitpro")
endif

TOPDIR ?= $(CURDIR)
include $(DEVKITPRO)/libnx/switch_rules

#---------------------------------------------------------------------------------
# Application metadata (embedded into .nacp and .nro)
#---------------------------------------------------------------------------------
APP_TITLE   := Le Secret de Velvet Cove
APP_AUTHOR  := Velvet Cove Homebrew
APP_VERSION := 1.0.0
APP_ICON    := icon.jpg

#---------------------------------------------------------------------------------
# Build layout
#---------------------------------------------------------------------------------
TARGET      := velvet_cove
BUILD       := build
SOURCES     := src
DATA        :=
INCLUDES    := src
ROMFS       := romfs
GAME        ?= velvet_cove

#---------------------------------------------------------------------------------
# Compiler, linker, and switch-sdl2 flags
#---------------------------------------------------------------------------------
ARCH        := -march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -fPIE

SDL2_CONFIG := $(PORTLIBS)/bin/sdl2-config
ifneq ($(wildcard $(SDL2_CONFIG)),)
	SDL2_CFLAGS := $(shell $(SDL2_CONFIG) --cflags)
	SDL2_LIBS   := $(shell $(SDL2_CONFIG) --libs)
else
	SDL2_CFLAGS := -I$(PORTLIBS)/include/SDL2
	SDL2_LIBS   := -lSDL2 -lEGL -lGLESv2 -lglapi -ldrm_nouveau
endif

CFLAGS      := -g -Wall -O2 -ffunction-sections $(ARCH) $(DEFINES)
CFLAGS      += $(INCLUDE) -D__SWITCH__ -I$(PORTLIBS)/include/SDL2 $(SDL2_CFLAGS)

CXXFLAGS    := $(CFLAGS) -std=gnu++17 -fno-rtti -fno-exceptions

ASFLAGS     := -g $(ARCH)
LDFLAGS     = -specs=$(DEVKITPRO)/libnx/switch.specs -g $(ARCH) -Wl,-Map,$(notdir $*.map)

LIBS        := $(SDL2_LIBS) -lSDL2 -lEGL -lGLESv2 -lglapi -ldrm_nouveau -lnx -lm

LIBDIRS     := $(PORTLIBS) $(LIBNX)

#---------------------------------------------------------------------------------
# Two-pass recursive build into $(BUILD) (standard devkitPro Switch rules)
#---------------------------------------------------------------------------------
ifneq ($(BUILD),$(notdir $(CURDIR)))

export OUTPUT  := $(CURDIR)/$(TARGET)
export TOPDIR  := $(CURDIR)

export VPATH   := $(foreach dir,$(SOURCES),$(CURDIR)/$(dir)) \
                  $(foreach dir,$(DATA),$(CURDIR)/$(dir))

export DEPSDIR := $(CURDIR)/$(BUILD)

CFILES         := $(foreach dir,$(SOURCES),$(notdir $(wildcard $(dir)/*.c)))
CPPFILES       := $(foreach dir,$(SOURCES),$(notdir $(wildcard $(dir)/*.cpp)))
SFILES         := $(foreach dir,$(SOURCES),$(notdir $(wildcard $(dir)/*.s)))
BINFILES       := $(foreach dir,$(DATA),$(notdir $(wildcard $(dir)/*.*)))

ifeq ($(strip $(CPPFILES)),)
	export LD := $(CC)
else
	export LD := $(CXX)
endif

export OFILES_BIN := $(addsuffix .o,$(BINFILES))
export OFILES_SRC := $(CPPFILES:.cpp=.o) $(CFILES:.c=.o) $(SFILES:.s=.o)
export OFILES     := $(OFILES_BIN) $(OFILES_SRC)
export HFILES_BIN := $(addsuffix .h,$(subst .,_,$(BINFILES)))

export INCLUDE    := $(foreach dir,$(INCLUDES),-I$(CURDIR)/$(dir)) \
                     $(foreach dir,$(LIBDIRS),-I$(dir)/include) \
                     -I$(CURDIR)/$(BUILD)

export LIBPATHS   := $(foreach dir,$(LIBDIRS),-L$(dir)/lib)

export APP_TITLE
export APP_AUTHOR
export APP_VERSION

ifeq ($(strip $(NO_ICON)),)
	ifneq ($(wildcard $(CURDIR)/$(APP_ICON)),)
		export NROFLAGS += --icon=$(CURDIR)/$(APP_ICON)
	else
		export NROFLAGS += --icon=$(LIBNX)/default_icon.jpg
	endif
endif

ifeq ($(strip $(NO_NACP)),)
	export NROFLAGS += --nacp=$(CURDIR)/$(TARGET).nacp
endif

ifneq ($(strip $(ROMFS)),)
	export NROFLAGS += --romfsdir=$(CURDIR)/$(ROMFS)
endif

.PHONY: $(BUILD) sync clean all

all: $(BUILD)

sync:
	@if [ -z "$(SKIP_SYNC)" ] && [ -f tools/sync_game_pack.py ]; then python3 tools/sync_game_pack.py $(GAME); fi

$(BUILD): sync
	@[ -d $@ ] || mkdir -p $@
	@$(MAKE) --no-print-directory -C $(BUILD) -f $(CURDIR)/Makefile

clean:
	@echo "Cleaning Switch build..."
	@rm -fr $(BUILD) $(TARGET).nro $(TARGET).nacp $(TARGET).elf

else

DEPENDS := $(OFILES:.o=.d)

.PHONY: all

all: $(OUTPUT).nro

ROMFS_FILES := $(shell find $(TOPDIR)/$(ROMFS) -type f 2>/dev/null)

ifeq ($(strip $(NO_NACP)),)
$(OUTPUT).nro: $(OUTPUT).elf $(OUTPUT).nacp $(ROMFS_FILES)
else
$(OUTPUT).nro: $(OUTPUT).elf $(ROMFS_FILES)
endif

$(OUTPUT).elf: $(OFILES)

$(OFILES_SRC): $(HFILES_BIN)

-include $(DEPENDS)

endif
