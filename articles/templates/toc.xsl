<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="2.0"
                xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
                xmlns:outline="http://wkhtmltopdf.org/outline"
                xmlns="http://www.w3.org/1999/xhtml">
  <xsl:output doctype-public="-//W3C//DTD XHTML 1.0 Strict//EN"
              doctype-system="http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd"
              indent="yes" />
  <xsl:template match="outline:outline">
      <html>
          <head>
              <title>Содержание</title>
              <meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
              <style>
                  .body {
                    width: 100%;
                  }
                  .container {
                      display: block;
                      margin: 0 auto !important;
                      max-width: 900px;
                      width: 900px;
                  }
                  .content {
                      box-sizing: border-box;
                      display: block;
                      margin: 20px auto;
                      max-width: 800px;
                  }
                  .main {
                      position: relative;
                      background-color: #ffffff;
                      border-radius: 40px 40px 0 0;
                      width: 100%;
                  }
                  h1 {
                      text-align: center;
                      font-size: 20px;
                      font-family: arial;
                  }
                  .table_of_contents {
                      display:block;
                      clear:both;
                      margin-top: 0;
                      margin-bottom: 0;
                  }
                  .table_of_contents h1 {
                      color: #6A19f2;
                      font-size: 40px;
                      text-align: center;
                      margin-top: 50;
                      margin-bottom: 50;
                  }
                  span {
                    float: right;
                  }
                  li {
                    list-style: none;
                  }
                  ul {
                      font-size: 20px;
                      font-family: arial;
                  }
                  ul ul {
                    font-size: 80%;
                  }
                  ul {
                    padding-left: 0em;
                  }
                  ul ul {
                    padding-left: 1em;
                    margin-top: 10px;
                  }
                  a {
                    text-decoration:none; color: black;
                  }
              </style>
          </head>
          <body>
              <div class="body">
                  <div class="container">

                      <div class="content">
                          <div class="main">
                              <div class="table_of_contents">
                                  <h1>Содержание</h1>
                                  <ul><xsl:apply-templates select="outline:item/outline:item"/></ul>
                              </div>
                          </div>
                      </div>
                  </div>
              </div>
          </body>
      </html>
  </xsl:template>
    <xsl:template match="outline:item">
        <li>
            <xsl:if test="starts-with(@title, '&#x200c;')">
                <div>
                    <a>
                        <xsl:if test="@link">
                            <xsl:attribute name="href"><xsl:value-of select="@link"/></xsl:attribute>
                        </xsl:if>
                        <xsl:if test="@backLink">
                            <xsl:attribute name="name"><xsl:value-of select="@backLink"/></xsl:attribute>
                        </xsl:if>
                        <xsl:value-of select="@title" />
                    </a>
                    <span> <xsl:value-of select="@page" /> </span>
                </div>
            </xsl:if>
            <ul>
                <xsl:comment>added to prevent self-closing tags in QtXmlPatterns</xsl:comment>
                <xsl:apply-templates select="outline:item"/>
            </ul>
        </li>
    </xsl:template>
</xsl:stylesheet>
