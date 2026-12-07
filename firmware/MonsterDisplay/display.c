#include <string.h>
#include <assert.h>
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_err.h"
#include "esp_lcd_panel_rgb.h"
#include "esp_lcd_panel_ops.h"
#include "user_config.h"
#include "src/st7701_bsp/esp_lcd_st7701.h"
#include "src/io_additions/esp_lcd_panel_io_additions.h"
#define EXAMPLE_LCD_BIT_PER_PIXEL 16
static const st7701_lcd_init_cmd_t lcd_init_cmds[] = 
{
//   cmd   data        data_size  delay_ms 1
  {0xFF,(uint8_t []){0x77,0x01,0x00,0x00,0x13},5,0},
  {0xEF,(uint8_t []){0x08},1,0},
  {0xFF,(uint8_t []){0x77,0x01,0x00,0x00,0x10},5,0},
  {0xC0,(uint8_t []){0xE5,0x02},2,0},
  {0xC1,(uint8_t []){0x15,0x0A},2,0},
  {0xC2,(uint8_t []){0x07,0x02},2,0},
  {0xCC,(uint8_t []){0x10},1,0},
  {0xB0,(uint8_t []){0x00,0x08,0x51,0x0D,0xCE,0x06,0x00,0x08,0x08,0x24,0x05,0xD0,0x0F,0x6F,0x36,0x1F},16,0},
  {0xB1,(uint8_t []){0x00,0x10,0x4F,0x0C,0x11,0x05,0x00,0x07,0x07,0x18,0x02,0xD3,0x11,0x6E,0x34,0x1F},16,0},
  {0xFF,(uint8_t []){0x77,0x01,0x00,0x00,0x11},5,0},
  {0xB0,(uint8_t []){0x4D},1,0},
  {0xB1,(uint8_t []){0x37},1,0},
  {0xB2,(uint8_t []){0x87},1,0},
  {0xB3,(uint8_t []){0x80},1,0},
  {0xB5,(uint8_t []){0x4A},1,0},
  {0xB7,(uint8_t []){0x85},1,0},
  {0xB8,(uint8_t []){0x21},1,0},
  {0xB9,(uint8_t []){0x00,0x13},2,0},
  {0xC0,(uint8_t []){0x09},1,0},
  {0xC1,(uint8_t []){0x78},1,0},
  {0xC2,(uint8_t []){0x78},1,0},
  {0xD0,(uint8_t []){0x88},1,0},
  {0xE0,(uint8_t []){0x80,0x00,0x02},3,100},
  {0xE1,(uint8_t []){0x0F,0xA0,0x00,0x00,0x10,0xA0,0x00,0x00,0x00,0x60,0x60},11,0},
  {0xE2,(uint8_t []){0x30,0x30,0x60,0x60,0x45,0xA0,0x00,0x00,0x46,0xA0,0x00,0x00,0x00},13,0},
  {0xE3,(uint8_t []){0x00,0x00,0x33,0x33},4,0},
  {0xE4,(uint8_t []){0x44,0x44},2,0},
  {0xE5,(uint8_t []){0x0F,0x4A,0xA0,0xA0,0x11,0x4A,0xA0,0xA0,0x13,0x4A,0xA0,0xA0,0x15,0x4A,0xA0,0xA0},16,0},
  {0xE6,(uint8_t []){0x00,0x00,0x33,0x33},4,0},
  {0xE7,(uint8_t []){0x44,0x44},2,0},
  {0xE8,(uint8_t []){0x10,0x4A,0xA0,0xA0,0x12,0x4A,0xA0,0xA0,0x14,0x4A,0xA0,0xA0,0x16,0x4A,0xA0,0xA0},16,0},
  {0xEB,(uint8_t []){0x02,0x00,0x4E,0x4E,0xEE,0x44,0x00},7,0},
  {0xED,(uint8_t []){0xFF,0xFF,0x04,0x56,0x72,0xFF,0xFF,0xFF,0xFF,0xFF,0xFF,0x27,0x65,0x40,0xFF,0xFF},16,0},
  {0xEF,(uint8_t []){0x08,0x08,0x08,0x40,0x3F,0x64},6,0},
  {0xFF,(uint8_t []){0x77,0x01,0x00,0x00,0x13},5,0},
  {0xE8,(uint8_t []){0x00,0x0E},2,0},
  {0xFF,(uint8_t []){0x77,0x01,0x00,0x00,0x00},5,0},
  {0x11,(uint8_t []){0x00},0,120},
  {0xFF,(uint8_t []){0x77,0x01,0x00,0x00,0x13},5,0},
  {0xE8,(uint8_t []){0x00,0x0C},2,10},
  {0xE8,(uint8_t []){0x00,0x00},2,0},
  {0xFF,(uint8_t []){0x77,0x01,0x00,0x00,0x00},5,0},
  {0x3A,(uint8_t []){0x55},1,0},
  {0x36,(uint8_t []){0x00},1,0},
  {0x35,(uint8_t []){0x00},1,0},
  {0x29,(uint8_t []){0x00},0,20},

  // Factory firmware leaves the experimental C3 command disabled.
};

static esp_lcd_panel_handle_t rgb_port_init(void)
{
  spi_line_config_t line_config = 
  {
    .cs_io_type = IO_TYPE_GPIO,             // Set to `IO_TYPE_GPIO` if using GPIO, same to below
    .cs_gpio_num = EXAMPLE_LCD_IO_SPI_CS,
    .scl_io_type = IO_TYPE_GPIO,
    .scl_gpio_num = EXAMPLE_LCD_IO_SPI_SCK,
    .sda_io_type = IO_TYPE_GPIO,
    .sda_gpio_num = EXAMPLE_LCD_IO_SPI_SDO,
    .io_expander = NULL,                        // Set to NULL if not using IO expander
  };
  esp_lcd_panel_io_3wire_spi_config_t io_config = ST7701_PANEL_IO_3WIRE_SPI_CONFIG(line_config, 0);
  esp_lcd_panel_io_handle_t io_handle = NULL;

  ESP_ERROR_CHECK(esp_lcd_new_panel_io_3wire_spi(&io_config, &io_handle));

  esp_lcd_rgb_panel_config_t rgb_config = {};
  rgb_config.clk_src = LCD_CLK_SRC_DEFAULT;
  rgb_config.psram_trans_align = 64;
  rgb_config.bounce_buffer_size_px = 10 * EXAMPLE_LCD_H_RES;
  rgb_config.num_fbs = 1;
  rgb_config.data_width = 16;
  rgb_config.bits_per_pixel = 16;
  rgb_config.de_gpio_num = EXAMPLE_LCD_IO_RGB_DE;
  rgb_config.pclk_gpio_num = EXAMPLE_LCD_IO_RGB_PCLK;
  rgb_config.vsync_gpio_num = EXAMPLE_LCD_IO_RGB_VSYNC;
  rgb_config.hsync_gpio_num = EXAMPLE_LCD_IO_RGB_HSYNC;
  rgb_config.flags.fb_in_psram = true;
  rgb_config.disp_gpio_num = -1;
  //BGR
  rgb_config.data_gpio_nums[0]  = EXAMPLE_LCD_IO_RGB_B0;
  rgb_config.data_gpio_nums[1]  = EXAMPLE_LCD_IO_RGB_B1;
  rgb_config.data_gpio_nums[2]  = EXAMPLE_LCD_IO_RGB_B2;
  rgb_config.data_gpio_nums[3]  = EXAMPLE_LCD_IO_RGB_B3;
  rgb_config.data_gpio_nums[4]  = EXAMPLE_LCD_IO_RGB_B4;

  rgb_config.data_gpio_nums[5]  = EXAMPLE_LCD_IO_RGB_G0;
  rgb_config.data_gpio_nums[6]  = EXAMPLE_LCD_IO_RGB_G1;
  rgb_config.data_gpio_nums[7]  = EXAMPLE_LCD_IO_RGB_G2;
  rgb_config.data_gpio_nums[8]  = EXAMPLE_LCD_IO_RGB_G3;
  rgb_config.data_gpio_nums[9]  = EXAMPLE_LCD_IO_RGB_G4;
  rgb_config.data_gpio_nums[10] = EXAMPLE_LCD_IO_RGB_G5;

  rgb_config.data_gpio_nums[11] = EXAMPLE_LCD_IO_RGB_R0;
  rgb_config.data_gpio_nums[12] = EXAMPLE_LCD_IO_RGB_R1;
  rgb_config.data_gpio_nums[13] = EXAMPLE_LCD_IO_RGB_R2;
  rgb_config.data_gpio_nums[14] = EXAMPLE_LCD_IO_RGB_R3;
  rgb_config.data_gpio_nums[15] = EXAMPLE_LCD_IO_RGB_R4;
  
  rgb_config.timings.pclk_hz = 18 * 1000 * 1000;
  rgb_config.timings.h_res = EXAMPLE_LCD_H_RES;
  rgb_config.timings.v_res = EXAMPLE_LCD_V_RES;
  rgb_config.timings.hsync_back_porch = 30;
  rgb_config.timings.hsync_front_porch = 30;  //30
  rgb_config.timings.hsync_pulse_width = 6;
  rgb_config.timings.vsync_back_porch = 20;
  rgb_config.timings.vsync_front_porch = 20;
  rgb_config.timings.vsync_pulse_width = 40;

  st7701_vendor_config_t vendor_config = {};
  vendor_config.rgb_config = &rgb_config;
  vendor_config.init_cmds = lcd_init_cmds;// Uncomment these line if use custom initialization commands
  vendor_config.init_cmds_size = sizeof(lcd_init_cmds) / sizeof(st7701_lcd_init_cmd_t);
  vendor_config.flags.mirror_by_cmd = 1;        // Only work when `enable_io_multiplex` is set to 
  vendor_config.flags.enable_io_multiplex = 0;  /**
                                                 * Set to 1 if panel IO is no longer needed after 
                                                 * If the panel IO pins are sharing other pins of 
                                                 * Please set it to 1 to release the pins.
                                                */
  const esp_lcd_panel_dev_config_t panel_config = 
  {
    .reset_gpio_num = EXAMPLE_LCD_IO_RGB_RESET,                           // Set to -1 if not use
    .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,     // Implemented by LCD command `36h`
    .bits_per_pixel = EXAMPLE_LCD_BIT_PER_PIXEL,    // Implemented by LCD command `3Ah` (16/18/24)
    .vendor_config = &vendor_config,
  };

  esp_lcd_panel_handle_t panel_handle = NULL;
  ESP_ERROR_CHECK(esp_lcd_new_panel_st7701(io_handle, &panel_config, &panel_handle));   /**
                                                                                         * Only create RGB when `enable_io_multiplex` is set to 0,
                                                                                         * or initialize st7701 meanwhile
                                                                                       */
  ESP_ERROR_CHECK(esp_lcd_panel_reset(panel_handle));             // Only reset RGB when `enable_io_multiplex` is set to 1, or reset st7701 meanwhile
  ESP_ERROR_CHECK(esp_lcd_panel_init(panel_handle));
  ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(panel_handle, true));              // Only initialize RGB when `enable_io_multiplex` is set to 1, or initialize st7701 meanwhile

  return panel_handle;
}

extern const uint16_t character_pixels[];
static esp_lcd_panel_handle_t display_panel;
static uint16_t *portrait;
void display_patch(uint16_t x,uint16_t y,uint16_t width,uint16_t height,const uint16_t *pixels) {
  for(int row=0;row<height;row++) {
    memcpy(portrait+(y+row)*320+x,pixels+row*width,width*sizeof(uint16_t));
  }
  ESP_ERROR_CHECK(esp_lcd_panel_draw_bitmap(display_panel,0,250,320,570,portrait));
}
void show_picture(void) {
  display_panel=rgb_port_init();
  uint16_t *white=heap_caps_malloc(320*820*sizeof(uint16_t),MALLOC_CAP_SPIRAM);
  portrait=heap_caps_malloc(320*320*sizeof(uint16_t),MALLOC_CAP_SPIRAM);
  assert(white&&portrait);
  memset(white,0xff,320*820*sizeof(uint16_t));
  ESP_ERROR_CHECK(esp_lcd_panel_draw_bitmap(display_panel,0,0,320,820,white));
  free(white);
  display_patch(0,0,320,320,character_pixels);
}
