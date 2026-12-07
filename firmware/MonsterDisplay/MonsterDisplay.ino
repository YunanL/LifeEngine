#include "lcd_bl_pwm_bsp.h"
#include "esp_heap_caps.h"
extern "C" {
  void show_picture(void);
  void display_patch(uint16_t x,uint16_t y,uint16_t width,uint16_t height,const uint16_t *pixels);
}

struct __attribute__((packed)) FrameHeader {
  char magic[4];
  uint32_t sequence;
  uint16_t x,y,width,height;
  uint32_t crc;
};
static_assert(sizeof(FrameHeader)==20,"Frame protocol header must be 20 bytes");
static uint8_t headerBytes[20];
static size_t headerCount=0,payloadCount=0,expected=0;
static uint8_t *payload=nullptr;
static FrameHeader frame;
static unsigned long lastByte=0,lastReady=0;

uint32_t crc32(const uint8_t *data,size_t length) {
  uint32_t crc=0xffffffff;
  for(size_t i=0;i<length;i++){
    crc^=data[i];
    for(int bit=0;bit<8;bit++)crc=(crc>>1)^(0xedb88320u&-(int32_t)(crc&1));
  }
  return ~crc;
}
void resetPacket(){headerCount=0;payloadCount=0;expected=0;}
void setup() {
  Serial.begin(921600);
  // Native USB CDC defaults to only 256 bytes; reserve a whole frame before READY.
  if(Serial.setRxBufferSize(65536)!=65536){
    Serial.println("LE_ERROR usb_buffer");while(true)delay(1000);
  }
  Serial.setTimeout(20);
  lcd_bl_pwm_bsp_init(LCD_PWM_MODE_255);
  show_picture();
  payload=(uint8_t*)heap_caps_malloc(51200,MALLOC_CAP_SPIRAM);
  if(!payload){Serial.println("LE_ERROR memory");while(true)delay(1000);}
  Serial.println("LE_READY 2 320 320");
}
void loop() {
  if(millis()-lastReady>=1000){Serial.println("LE_READY 2 320 320");lastReady=millis();}
  if((headerCount||payloadCount)&&millis()-lastByte>1500){
    resetPacket();Serial.println("LE_ERROR incomplete_frame");
  }
  while(Serial.available()) {
    lastByte=millis();
    if(!expected) {
      const uint8_t byte=Serial.read();
      if(headerCount<4) {
        const char *magic="LEF1";
        if(byte==(uint8_t)magic[headerCount])headerBytes[headerCount++]=byte;
        else {headerCount=byte=='L'?1:0;if(headerCount)headerBytes[0]='L';}
      } else headerBytes[headerCount++]=byte;
      if(headerCount==sizeof(FrameHeader)) {
        memcpy(&frame,headerBytes,sizeof(frame));
        if(!frame.width||!frame.height||frame.width>320||frame.height>320||
            frame.x>320-frame.width||frame.y>320-frame.height||
            (size_t)frame.width*frame.height*2>51200){
          resetPacket();Serial.println("LE_ERROR bounds");continue;
        }
        expected=(size_t)frame.width*frame.height*2;payloadCount=0;
      }
    } else {
      const size_t count=min(expected-payloadCount,(size_t)Serial.available());
      payloadCount+=Serial.readBytes(payload+payloadCount,count);
      if(payloadCount==expected) {
        if(crc32(payload,expected)!=frame.crc)Serial.println("LE_ERROR crc");
        else {
          display_patch(frame.x,frame.y,frame.width,frame.height,(const uint16_t*)payload);
          Serial.printf("LE_ACK %lu\n",(unsigned long)frame.sequence);
        }
        resetPacket();
      }
    }
  }
  delay(1);
}
